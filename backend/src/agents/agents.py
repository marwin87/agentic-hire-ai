from functools import lru_cache

from src.agents.scout import ScoutAgent
from src.agents.orchestrator import OrchestratorAgent
from src.agents.tailor import TailorAgent
from src.tools.vectordb import CVVectorManager
from src.tools.job_validator import JobValidator
from src.config.settings import config
from src.llm import build_chat_model, build_embeddings
from uuid import UUID, uuid4


def build_vector_manager(
    user_id: UUID, cv_cache_dir: str = config.cv_upload_dir
) -> CVVectorManager:
    vision_model = build_chat_model(
        config.vision_model_name,
        # OpenRouter reserves credit for the whole allowance, per parallel page
        max_completion_tokens=config.vision_max_tokens,
    )
    return CVVectorManager(
        vision_model=vision_model,
        embeddings=build_embeddings(),
        user_id=user_id,
        cv_cache_dir=cv_cache_dir,
    )


class AgentFactory:
    """
    Central factory to initialize and provide agents/tools
    with consistent configuration.
    """

    scout: ScoutAgent
    orchestrator: OrchestratorAgent
    tailor: TailorAgent
    job_validator: JobValidator
    vector_manager: CVVectorManager

    def __init__(self, user_id: UUID | None = None) -> None:
        # Use provided user_id or generate a default for MVP single-user mode
        self.user_id = user_id or uuid4()

        self.vector_manager = build_vector_manager(self.user_id)

        scout_llm = build_chat_model(config.scout_model_name)
        orchestrator_llm = build_chat_model(config.orchestrator_model_name)
        tailor_llm = build_chat_model(
            config.tailor_model_name, temperature=config.tailor_temperature
        )
        validator_llm = build_chat_model(config.validator_model_name)

        # Inject them into the agents and tools
        self.scout = ScoutAgent(llm=scout_llm)
        self.orchestrator = OrchestratorAgent(
            llm=orchestrator_llm,
            vector_manager=self.vector_manager,
            user_id=self.user_id,
        )
        self.tailor = TailorAgent(llm=tailor_llm)
        self.job_validator = JobValidator(llm=validator_llm)


@lru_cache(maxsize=config.agent_factory_cache_size)
def get_agent_factory(user_id: UUID | None = None) -> AgentFactory:
    """Returns a cached AgentFactory instance scoped to the given user_id.

    lru_cache caps memory use (LRU eviction); the old unbounded
    dict grew forever — one entry per unique user_id, never freed.
    """
    return AgentFactory(user_id=user_id)
