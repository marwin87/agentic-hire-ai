from functools import lru_cache

from src.agents.scout import ScoutAgent
from src.agents.orchestrator import OrchestratorAgent
from src.agents.tailor import TailorAgent
from src.tools.vectordb import CVVectorManager
from src.config.settings import config
from src.llm import get_provider
from uuid import UUID, uuid4


def build_vector_manager(
    user_id: UUID, cv_cache_dir: str = config.cv_upload_dir
) -> CVVectorManager:
    provider = get_provider()
    return CVVectorManager(
        vision_model=provider.chat_model("vision"),
        embeddings=provider.embeddings(),
        user_id=user_id,
        cv_cache_dir=cv_cache_dir,
        embedding_model=provider.embedding_model_name,
    )


class AgentFactory:
    """
    Central factory to initialize and provide agents/tools
    with consistent configuration.
    """

    scout: ScoutAgent
    orchestrator: OrchestratorAgent
    tailor: TailorAgent
    vector_manager: CVVectorManager

    def __init__(self, user_id: UUID | None = None) -> None:
        # Use provided user_id or generate a default for MVP single-user mode
        self.user_id = user_id or uuid4()

        self.vector_manager = build_vector_manager(self.user_id)

        provider = get_provider()
        self.scout = ScoutAgent(llm=provider.chat_model("scout"))
        self.orchestrator = OrchestratorAgent(
            llm=provider.chat_model("orchestrator"),
            vector_manager=self.vector_manager,
            user_id=self.user_id,
        )
        self.tailor = TailorAgent(llm=provider.chat_model("tailor"))


@lru_cache(maxsize=config.agent_factory_cache_size)
def get_agent_factory(user_id: UUID | None = None) -> AgentFactory:
    """Returns a cached AgentFactory instance scoped to the given user_id.

    lru_cache caps memory use (LRU eviction); the old unbounded
    dict grew forever — one entry per unique user_id, never freed.
    """
    return AgentFactory(user_id=user_id)
