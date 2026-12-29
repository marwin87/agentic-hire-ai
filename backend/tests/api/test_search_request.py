"""What a search request must contain."""

import pytest
from pydantic import ValidationError

from src.api.schemas import OrchestrateRequest


@pytest.mark.parametrize("body", [{}, {"criteria": ""}, {"criteria": None}])
def test_search_request_needs_criteria(body: dict[str, object]) -> None:
    with pytest.raises(ValidationError, match="criteria"):
        OrchestrateRequest.model_validate(body)
