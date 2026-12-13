import pytest

from app.ai.llm.gemini import (
    LLMServiceUnavailableError,
)


def test_llm_service_unavailable_error() -> None:

    error = LLMServiceUnavailableError()

    assert str(error) == (
        "LLM service temporarily unavailable. "
        "Please retry later."
    )


def test_llm_service_unavailable_error_custom_message() -> None:

    error = LLMServiceUnavailableError(
        "Gemini quota exhausted."
    )

    assert str(error) == (
        "Gemini quota exhausted."
    )