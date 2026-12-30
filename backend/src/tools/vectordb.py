import os
import base64
import re
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from typing import Any, cast
from uuid import UUID

# OS Dependencies Check
try:
    from pdf2image import convert_from_path
    from PIL import Image  # noqa: F401 - availability check
except ImportError:
    print("❌ ERROR: Missing dependencies. Run: pip install pdf2image pillow")
    raise

from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter,
)
from loguru import logger

from pydantic import BaseModel, Field
from src.utils import cv_log
from src.utils.hashing import sha256_hex
from src.db.repositories import CVEmbeddingRepository
from src.db.models import CVEmbedding
from src.db.database import get_session_factory
from src.config.settings import config


class CVDetectionResult(BaseModel):
    """Structured output for CV/resume page detection."""

    is_cv: bool = Field(description="True if the document page is a CV or resume")
    reason: str = Field(description="Brief description of what the document contains")


class CVVectorManager:
    """
    Manages CV ingestion and retrieval using pgvector backend.
    Vision pipeline: PDF → Vision LLM OCR → chunks → embeddings → pgvector.
    """

    def __init__(
        self,
        vision_model: BaseChatModel,
        embeddings: Embeddings,
        user_id: UUID,
        cv_cache_dir: str = config.cv_upload_dir,
        embedding_model: str = config.embedded_model_name,
    ) -> None:
        self.vision_model = vision_model
        self.embeddings = embeddings
        self.embedding_model = embedding_model
        self.user_id = user_id
        self.cv_cache_dir = cv_cache_dir
        os.makedirs(self.cv_cache_dir, exist_ok=True)

    @staticmethod
    def _pdf_to_base64_images(file_path: str) -> list[str]:
        images = convert_from_path(file_path, dpi=config.cv_ocr_dpi)
        base64_images = []

        for image in images:
            buffered = BytesIO()
            image.save(buffered, format="JPEG", quality=config.cv_ocr_jpeg_quality)
            encoded_image = base64.b64encode(buffered.getvalue()).decode("utf-8")
            base64_images.append(encoded_image)

        return base64_images

    @staticmethod
    def _normalize_bullets(text: str) -> str:
        return re.sub(r"[•\-\*]", "\n•", text)

    @staticmethod
    def _docx_to_markdown(file_path: str) -> str:
        """Convert a .docx file into the same Markdown shape the Vision-OCR
        path produces, so it flows through the existing header-based chunking
        unchanged.
        """
        document = DocxDocument(file_path)
        lines: list[str] = []

        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue

            style_name = paragraph.style.name if paragraph.style else ""
            if style_name in ("Title", "Heading 1"):
                lines.append(f"# {text}")
            elif style_name == "Heading 2":
                lines.append(f"## {text}")
            elif style_name == "Heading 3":
                lines.append(f"### {text}")
            elif style_name.startswith("List"):
                # paragraph.text omits the bullet glyph for native Word list
                # styles (numPr numbering XML, not literal text runs) —
                # reconstruct it here or list structure is silently dropped.
                lines.append(f"• {text}")
            else:
                lines.append(text)

        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    lines.append(" | ".join(cells))

        return "\n".join(lines)

    def _detect_if_cv(self, b64_img: str) -> None:
        """Raises ValueError if the first page does not appear to be a CV/resume."""
        detector = self.vision_model.with_structured_output(CVDetectionResult)
        human_msg = HumanMessage(
            content=[
                {
                    "type": "text",
                    "text": "Examine this document page. Is it a CV or resume? Describe what you see.",
                },
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{b64_img}",
                        "detail": "low",
                    },
                },
            ]
        )
        result = cast(CVDetectionResult, detector.invoke([human_msg]))
        if not result.is_cv:
            raise ValueError(result.reason)

    def _detect_if_cv_from_text(self, text: str) -> None:
        """Text-only sibling of `_detect_if_cv` for the docx path, which never
        produces a page image. Raises ValueError if the text does not appear
        to be a CV/resume.
        """
        detector = self.vision_model.with_structured_output(CVDetectionResult)
        # First-page-equivalent budget: mirrors the token footprint of the
        # single low-detail page image _detect_if_cv sends for the same check.
        human_msg = HumanMessage(
            content=(
                "Examine this document text. Is it a CV or resume? Describe "
                f"what you see.\n\n{text[: config.cv_classification_sample_chars]}"
            )
        )
        result = cast(CVDetectionResult, detector.invoke([human_msg]))
        if not result.is_cv:
            raise ValueError(result.reason)

    def _process_single_page(self, page_data: tuple[int, str, int]) -> str:
        index, b64_img, total = page_data
        logger.debug(f"[VECTOR_DB] Processing page {index + 1}/{total}")

        system_msg = SystemMessage(
            content="You are an expert recruitment assistant specializing in CV transcription."
        )
        human_msg = HumanMessage(
            content=[
                {
                    "type": "text",
                    "text": (
                        "Transcribe the CV page in Markdown.\n"
                        "# for name\n"
                        "## for sections (Experience, Education, Skills)\n"
                        "### for entries (jobs, degrees)"
                    ),
                },
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{b64_img}",
                        "detail": "high",
                    },
                },
            ]
        )
        response = self.vision_model.invoke([system_msg, human_msg])
        cv_log.add(self.user_id, f"Page {index + 1}/{total} transcribed")
        cv_log.page_done(self.user_id)
        content = response.content
        if isinstance(content, str):
            return content
        return str(content)

    @staticmethod
    def _split_experience_block(text: str) -> list[str]:
        """
        Splits experience section into job-level chunks using ### headers.
        """
        jobs = re.split(r"\n(?=### )", text)
        return [job.strip() for job in jobs if job.strip()]

    async def ingest_cv_async(self, file_path: str) -> dict[str, Any]:
        """Read the CV, split it into chunks and store their embeddings."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Resume not found at: {file_path}")

        file_hash = sha256_hex(Path(file_path).read_bytes())
        full_text = await self._read_cv_text(file_path, file_hash)
        cv_log.add(self.user_id, f"Text ready ({len(full_text)} characters)")

        chunks = self._split_into_chunks(full_text)
        self._log_sections(chunks)
        await self._store_chunks(chunks)

        return {"status": "success", "chunks_stored": len(chunks), "hash": file_hash}

    async def _read_cv_text(self, file_path: str, file_hash: str) -> str:
        """Text of the CV: from the cache, the DOCX file or the vision model."""
        # Cache of the text read from this exact file: a new file must not reuse it
        cache_path = os.path.join(
            self.cv_cache_dir, f"cv_text_{self.user_id}_{file_hash}.md"
        )
        if os.path.exists(cache_path):
            logger.info(
                "[VECTOR_DB] CV unchanged. Re-embedding from text cache "
                "(skipping Vision LLM)..."
            )
            with open(cache_path) as cache_file:
                cached_text = cache_file.read()
            cv_log.add(self.user_id, "Using the saved text of this exact file")
            return cached_text

        if os.path.splitext(file_path)[1].lower() == ".docx":
            raw_text = await self._read_docx(file_path)
        else:
            raw_text = await self._read_pdf(file_path)

        full_text = self._normalize_bullets(raw_text)
        with open(cache_path, "w") as cache_file:
            cache_file.write(full_text)
        logger.info(f"[VECTOR_DB] Text reconstructed ({len(full_text)} chars)")
        return full_text

    async def _read_docx(self, file_path: str) -> str:
        logger.info("[VECTOR_DB] Reading CV via docx text extraction...")
        cv_log.add(self.user_id, "Extracting text from the DOCX file")
        try:
            text = self._docx_to_markdown(file_path)
        except PackageNotFoundError as error:
            raise ValueError("This DOCX file is invalid or corrupted.") from error

        if len(text.strip()) < config.cv_min_docx_text_chars:
            raise ValueError(
                "This DOCX has no extractable text — try exporting as PDF instead."
            )

        logger.info("[VECTOR_DB] Verifying document is a CV...")
        await asyncio.to_thread(self._detect_if_cv_from_text, text)
        cv_log.add(self.user_id, "✓ This looks like a CV")
        return text

    async def _read_pdf(self, file_path: str) -> str:
        logger.info("[VECTOR_DB] Reading CV via Vision model...")
        images = await asyncio.to_thread(self._pdf_to_base64_images, file_path)
        cv_log.add(self.user_id, f"Reading {len(images)} page(s) with the vision model")

        cv_log.set_stage(self.user_id, "checking", pages_total=len(images))
        logger.info("[VECTOR_DB] Verifying document is a CV...")
        await asyncio.to_thread(self._detect_if_cv, images[0])
        cv_log.add(self.user_id, "✓ This looks like a CV")
        cv_log.set_stage(self.user_id, "reading")

        pages = [(index, image, len(images)) for index, image in enumerate(images)]
        with ThreadPoolExecutor() as executor:
            loop = asyncio.get_running_loop()
            transcripts = await asyncio.gather(
                *(
                    loop.run_in_executor(executor, self._process_single_page, page)
                    for page in pages
                )
            )
        return "\n\n".join(transcripts)

    def _split_into_chunks(self, text: str) -> list[Document]:
        """Split by Markdown headers; experience sections also by job."""
        header_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=[
                ("#", "Header 1"),
                ("##", "Header 2"),
                ("###", "Header 3"),
            ],
            strip_headers=False,
        )
        size_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.rag_chunk_size,
            chunk_overlap=config.rag_chunk_overlap,
            separators=["\n\n", "\n", "•", ". "],
        )

        chunks: list[Document] = []
        for document in header_splitter.split_text(text):
            section = (document.metadata.get("Header 2") or "").lower()
            if "experience" in section:
                label = "experience"
                parts: list[str] = []
                for job in self._split_experience_block(document.page_content):
                    if len(job) > config.rag_experience_chunk_threshold:
                        parts.extend(size_splitter.split_text(job))
                    else:
                        parts.append(job)
            else:
                label = section or "general"
                parts = size_splitter.split_text(document.page_content)

            metadata = {**document.metadata, "section": label}
            chunks.extend(
                Document(page_content=part, metadata=metadata) for part in parts
            )

        if not chunks:
            raise RuntimeError("No chunks generated from CV.")
        return chunks

    def _log_sections(self, chunks: list[Document]) -> None:
        sections = Counter(
            str(chunk.metadata.get("section", "other")).title() for chunk in chunks
        )
        cv_log.add(
            self.user_id,
            f"Split into {len(chunks)} chunks: "
            + ", ".join(f"{name} {count}" for name, count in sections.most_common()),
        )

    async def _store_chunks(self, chunks: list[Document]) -> None:
        """Replace the user's embeddings with those of the new chunks."""
        cv_log.set_stage(self.user_id, "saving")
        cv_log.add(self.user_id, f"Embedding {len(chunks)} chunks")
        factory = get_session_factory()
        async with factory() as session:
            await CVEmbeddingRepository.delete_by_user(session, self.user_id)

            rows: list[CVEmbedding] = []
            for chunk in chunks:
                vector = await asyncio.to_thread(
                    self.embeddings.embed_query, chunk.page_content
                )
                rows.append(
                    CVEmbedding(
                        user_id=self.user_id,
                        chunk_text=chunk.page_content,
                        embedding=vector,
                        embedding_model=self.embedding_model,
                    )
                )

            await CVEmbeddingRepository.bulk_insert(session, rows)
            await session.commit()

        cv_log.add(self.user_id, "✓ Saved to pgvector, ready to search")
        logger.info(f"[VECTOR_DB] Stored {len(chunks)} structured chunks in pgvector.")

    async def get_context_async(self, query: str, limit: int | None = None) -> str:
        """Retrieve relevant CV chunks from pgvector using semantic search."""
        factory = get_session_factory()
        async with factory() as session:
            # Generate embedding for query (use async method)
            query_embedding = await self.embeddings.aembed_query(query)

            # Search pgvector for similar chunks (cosine distance, user-filtered)
            results = await CVEmbeddingRepository.search_by_user_and_query(
                session,
                self.user_id,
                query_embedding,
                limit=limit or config.cv_context_chunks,
                embedding_model=self.embedding_model,
            )

            if not results:
                return ""

            context_parts: list[str] = []
            for embedding in results:
                context_parts.append(str(embedding.chunk_text))

            return "\n---\n".join(context_parts)
