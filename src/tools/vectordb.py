import os
import base64
import hashlib
import re
import asyncio
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from typing import Any
from uuid import UUID

# OS Dependencies Check
try:
    from pdf2image import convert_from_path
    from PIL import Image
except ImportError:
    print("❌ ERROR: Missing dependencies. Run: pip install pdf2image pillow")
    raise

from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.documents import Document
from langchain_text_splitters import (
    RecursiveCharacterTextSplitter,
    MarkdownHeaderTextSplitter,
)
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from pydantic import BaseModel, Field
from src.utils import cv_log
from src.db.repositories import CVEmbeddingRepository, CVFileRepository
from src.db.models import CVEmbedding
from src.db.database import get_session_factory
from src.config.settings import config

MIN_DOCX_TEXT_LENGTH = 100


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
        vision_model: Any,
        embeddings: Any,
        user_id: UUID,
        cv_cache_dir: str = "data/cv",
    ) -> None:
        self.vision_model = vision_model
        self.embeddings = embeddings  # type: ignore
        self.user_id = user_id
        self.cv_cache_dir = cv_cache_dir
        os.makedirs(self.cv_cache_dir, exist_ok=True)

    def _run_async(self, coro: Any) -> Any:
        """Run an async coroutine from a synchronous context.

        Safe whether called directly or from a thread (via asyncio.to_thread).
        When an event loop is already running (e.g. FastAPI/Uvicorn), delegates
        to a worker thread so asyncio.run() gets a clean loop.
        """
        try:
            asyncio.get_running_loop()
            # Already inside a running loop — delegate to a fresh thread.
            with ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(asyncio.run, coro).result()
        except RuntimeError:
            # No running loop — safe to run directly.
            return asyncio.run(coro)

    @staticmethod
    def _calculate_file_hash(file_path: str) -> str:
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()

    @staticmethod
    def _pdf_to_base64_images(file_path: str) -> list[str]:
        images = convert_from_path(file_path, dpi=150)
        base64_images = []

        for img in images:
            buffered = BytesIO()
            img.save(buffered, format="JPEG", quality=85)
            img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
            base64_images.append(img_str)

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
        result: CVDetectionResult = detector.invoke([human_msg])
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
                f"what you see.\n\n{text[:2000]}"
            )
        )
        result: CVDetectionResult = detector.invoke([human_msg])
        if not result.is_cv:
            raise ValueError(result.reason)

    def _process_single_page(self, page_data: tuple) -> str:
        i, b64_img, total = page_data
        logger.debug(f"[VECTOR_DB] Processing page {i + 1}/{total}")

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
        cv_log.add(self.user_id, f"Page {i + 1}/{total} transcribed")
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
        """Async version of CV ingestion that stores to pgvector."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Resume not found at: {file_path}")

        new_hash = self._calculate_file_hash(file_path)

        # Cache of the text read from this exact file: a new file must not reuse it
        cache_path = os.path.join(
            self.cv_cache_dir, f"cv_text_{self.user_id}_{new_hash}.md"
        )
        if os.path.exists(cache_path):
            logger.info(
                "[VECTOR_DB] CV unchanged. Re-embedding from text cache (skipping Vision LLM)..."
            )
            with open(cache_path, "r") as f:
                full_text = f.read()
            logger.info(f"[VECTOR_DB] Text loaded from cache ({len(full_text)} chars)")
            cv_log.add(self.user_id, "Using the saved text of this exact file")
        elif os.path.splitext(file_path)[1].lower() == ".docx":
            logger.info("[VECTOR_DB] Reading CV via docx text extraction...")
            cv_log.add(self.user_id, "Extracting text from the DOCX file")
            try:
                full_text = self._docx_to_markdown(file_path)
            except PackageNotFoundError as e:
                raise ValueError("This DOCX file is invalid or corrupted.") from e

            if len(full_text.strip()) < MIN_DOCX_TEXT_LENGTH:
                raise ValueError(
                    "This DOCX has no extractable text — try exporting as "
                    "PDF instead."
                )

            logger.info("[VECTOR_DB] Verifying document is a CV...")
            await asyncio.to_thread(self._detect_if_cv_from_text, full_text)
            cv_log.add(self.user_id, "✓ This looks like a CV")

            full_text = self._normalize_bullets(full_text)

            with open(cache_path, "w") as f:
                f.write(full_text)
        else:
            logger.info("[VECTOR_DB] Reading CV via Vision model...")
            base64_images = await asyncio.to_thread(
                self._pdf_to_base64_images, file_path
            )
            cv_log.add(
                self.user_id,
                f"Reading {len(base64_images)} page(s) with the vision model",
            )

            logger.info("[VECTOR_DB] Verifying document is a CV...")
            await asyncio.to_thread(self._detect_if_cv, base64_images[0])
            cv_log.add(self.user_id, "✓ This looks like a CV")

            page_data = [
                (i, img, len(base64_images)) for i, img in enumerate(base64_images)
            ]

            with ThreadPoolExecutor() as executor:
                loop = asyncio.get_running_loop()
                clean_text_parts = await asyncio.gather(
                    *(
                        loop.run_in_executor(executor, self._process_single_page, page)
                        for page in page_data
                    )
                )

            full_text = "\n\n".join(clean_text_parts)
            full_text = self._normalize_bullets(full_text)

            with open(cache_path, "w") as f:
                f.write(full_text)

            logger.info(f"[VECTOR_DB] Text reconstructed ({len(full_text)} chars)")

        cv_log.add(self.user_id, f"Text ready ({len(full_text)} characters)")

        # --- Markdown Header Split ---
        headers_to_split_on = [
            ("#", "Header 1"),
            ("##", "Header 2"),
            ("###", "Header 3"),
        ]

        markdown_splitter = MarkdownHeaderTextSplitter(
            headers_to_split_on=headers_to_split_on,
            strip_headers=False,
        )

        md_docs = markdown_splitter.split_text(full_text)

        # --- Improved Recursive Splitter ---
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.rag_chunk_size,
            chunk_overlap=config.rag_chunk_overlap,
            separators=["\n\n", "\n", "•", ". "],
        )

        final_chunks: list[Document] = []

        for doc in md_docs:
            section = (doc.metadata.get("Header 2") or "").lower()

            # --- EXPERIENCE: custom job-level splitting ---
            if "experience" in section:
                jobs = self._split_experience_block(doc.page_content)

                for job in jobs:
                    if len(job) > config.rag_experience_chunk_threshold:
                        sub_chunks = text_splitter.split_text(job)
                        for chunk in sub_chunks:
                            final_chunks.append(
                                Document(
                                    page_content=chunk,
                                    metadata={**doc.metadata, "section": "experience"},
                                )
                            )
                    else:
                        final_chunks.append(
                            Document(
                                page_content=job,
                                metadata={**doc.metadata, "section": "experience"},
                            )
                        )

            # --- OTHER SECTIONS ---
            else:
                chunks = text_splitter.split_text(doc.page_content)

                for chunk in chunks:
                    final_chunks.append(
                        Document(
                            page_content=chunk,
                            metadata={
                                **doc.metadata,
                                "section": section or "general",
                            },
                        )
                    )

        if not final_chunks:
            raise RuntimeError("No chunks generated from CV.")

        sections = Counter(
            str(doc.metadata.get("section", "other")).title() for doc in final_chunks
        )
        cv_log.add(
            self.user_id,
            f"Split into {len(final_chunks)} chunks: "
            + ", ".join(f"{name} {n}" for name, n in sections.most_common()),
        )
        cv_log.add(self.user_id, f"Embedding {len(final_chunks)} chunks")

        # --- Generate embeddings and store in pgvector ---
        factory = get_session_factory()
        async with factory() as session:
            # Delete existing embeddings for this user
            await CVEmbeddingRepository.delete_by_user(session, self.user_id)

            # Create CVEmbedding objects with embeddings
            embeddings_list: list[CVEmbedding] = []
            for doc_chunk in final_chunks:
                embedding_vector = await asyncio.to_thread(
                    self.embeddings.embed_query, doc_chunk.page_content
                )
                cv_embedding = CVEmbedding(
                    user_id=self.user_id,
                    chunk_text=doc_chunk.page_content,
                    embedding=embedding_vector,
                )
                embeddings_list.append(cv_embedding)

            # Bulk insert into pgvector
            await CVEmbeddingRepository.bulk_insert(session, embeddings_list)
            await session.commit()

        cv_log.add(self.user_id, "✓ Saved to pgvector, ready to search")
        logger.info(
            f"[VECTOR_DB] Stored {len(final_chunks)} structured chunks in pgvector."
        )
        return {
            "status": "success",
            "chunks_stored": len(final_chunks),
            "hash": new_hash,
        }

    def ingest_cv(self, file_path: str) -> dict[str, Any]:
        """Synchronous wrapper for CV ingestion (called via asyncio.to_thread)."""
        result: dict[str, Any] = self._run_async(self.ingest_cv_async(file_path))
        return result

    async def get_context_async(self, query: str, limit: int = 5) -> str:
        """Retrieve relevant CV chunks from pgvector using semantic search."""
        factory = get_session_factory()
        async with factory() as session:
            # Generate embedding for query (use async method)
            query_embedding = await self.embeddings.aembed_query(query)

            # Search pgvector for similar chunks (cosine distance, user-filtered)
            results = await CVEmbeddingRepository.search_by_user_and_query(
                session, self.user_id, query_embedding, limit=limit
            )

            if not results:
                return ""

            context_parts: list[str] = []
            for embedding in results:
                context_parts.append(str(embedding.chunk_text))

            return "\n---\n".join(context_parts)

    def get_context(self, query: str, limit: int = 5) -> str:
        """Synchronous wrapper for context retrieval (called via asyncio.to_thread)."""
        result: str = self._run_async(self.get_context_async(query, limit))
        return result

    async def get_full_resume_text_async(self) -> str:
        """Retrieve all CV chunks for this user from pgvector."""
        from sqlalchemy import select

        factory = get_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(CVEmbedding)
                .where(CVEmbedding.user_id == self.user_id)
                .order_by(CVEmbedding.created_at)
            )
            embeddings = result.scalars().all()

            if not embeddings:
                raise RuntimeError("No CV embeddings found.")

            chunks = [e.chunk_text for e in embeddings]
            return "\n".join(chunks)

    def get_full_resume_text(self) -> str:
        """Synchronous wrapper to get full resume (called via asyncio.to_thread)."""
        result: str = self._run_async(self.get_full_resume_text_async())
        return result
