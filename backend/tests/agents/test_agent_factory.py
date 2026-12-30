"""Tests for AgentFactory initialization and get_agent_factory cache."""

from unittest.mock import patch
from uuid import uuid4

from src.agents.agents import (
    AgentFactory,
    build_vector_manager,
    get_agent_factory,
)


def _patch_all() -> list:
    return [
        patch("src.agents.agents.get_provider"),
        patch("src.agents.agents.build_vector_manager"),
        patch("src.agents.agents.ScoutAgent"),
        patch("src.agents.agents.OrchestratorAgent"),
        patch("src.agents.agents.TailorAgent"),
    ]


def test_agent_factory_creates_all_agents() -> None:
    patches = _patch_all()
    mocks = [patcher.start() for patcher in patches]
    try:
        factory = AgentFactory()
        assert factory.scout is mocks[2].return_value
        assert factory.orchestrator is mocks[3].return_value
        assert factory.tailor is mocks[4].return_value
    finally:
        for patcher in patches:
            patcher.stop()


def test_agent_factory_uses_provided_user_id() -> None:
    user_id = uuid4()
    patches = _patch_all()
    [patcher.start() for patcher in patches]
    try:
        factory = AgentFactory(user_id=user_id)
        assert factory.user_id == user_id
    finally:
        for patcher in patches:
            patcher.stop()


def test_agent_factory_generates_default_user_id_when_none() -> None:
    patches = _patch_all()
    [patcher.start() for patcher in patches]
    try:
        factory = AgentFactory(user_id=None)
        assert factory.user_id is not None
    finally:
        for patcher in patches:
            patcher.stop()


def test_get_agent_factory_returns_cached_instance() -> None:
    get_agent_factory.cache_clear()
    patches = _patch_all()
    [patcher.start() for patcher in patches]
    try:
        first_factory = get_agent_factory()
        second_factory = get_agent_factory()
        assert first_factory is second_factory
    finally:
        for patcher in patches:
            patcher.stop()
        get_agent_factory.cache_clear()


def test_get_agent_factory_scopes_by_user_id() -> None:
    get_agent_factory.cache_clear()
    uid1, uid2 = uuid4(), uuid4()
    patches = _patch_all()
    [patcher.start() for patcher in patches]
    try:
        first_factory = get_agent_factory(user_id=uid1)
        second_factory = get_agent_factory(user_id=uid2)
        assert first_factory is not second_factory
    finally:
        for patcher in patches:
            patcher.stop()
        get_agent_factory.cache_clear()


def test_vector_manager_takes_its_models_from_the_provider() -> None:
    with (
        patch("src.agents.agents.get_provider") as get_provider,
        patch("src.agents.agents.CVVectorManager") as manager,
    ):
        build_vector_manager(uuid4(), "cache")
    provider = get_provider.return_value
    provider.chat_model.assert_called_once_with("vision")
    assert manager.call_args.kwargs["embeddings"] is provider.embeddings.return_value
    assert manager.call_args.kwargs["embedding_model"] is provider.embedding_model_name
