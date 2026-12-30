"""CI has no Ollama: the provider chosen there must reach the API container."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_compose_forwards_the_provider() -> None:
    compose = (ROOT / "docker-compose.yml").read_text()
    assert "AGENTIC_HIRE_LLM_PROVIDER: ${AGENTIC_HIRE_LLM_PROVIDER:-ollama}" in compose


def test_ci_e2e_job_uses_openrouter() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    job = workflow[
        workflow.index("  integration:") : workflow.index(
            "    steps:", workflow.index("  integration:")
        )
    ]
    assert "AGENTIC_HIRE_LLM_PROVIDER: openrouter" in job
