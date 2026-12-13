from __future__ import annotations

from collections.abc import AsyncIterator

from google import genai
from google.genai import types
from google.genai.errors import (
    ClientError,
    ServerError,
)

from app.config.settings import get_settings


class LLMServiceUnavailableError(Exception):
    """Raised when Gemini is temporarily unavailable or quota is exhausted."""

    def __init__(
        self,
        message: str = (
            "LLM service temporarily unavailable. "
            "Please retry later."
        ),
    ) -> None:
        super().__init__(message)


class LLMConfigurationError(Exception):
    """Raised when Gemini rejects a permanent configuration/request problem."""

    def __init__(
        self,
        message: str = "LLM service configuration error.",
    ) -> None:
        super().__init__(message)


class GeminiLLM:

    def __init__(self) -> None:

        settings = get_settings()

        if not settings.gemini_api_key:
            raise LLMConfigurationError(
                "Gemini API key is not configured."
            )

        self.client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(
                timeout=30_000,
            ),
        )

        self.model = settings.gemini_model

    @staticmethod
    def _is_quota_error(
        exc: Exception,
    ) -> bool:

        status_code = getattr(
            exc,
            "code",
            None,
        )

        if status_code == 429:
            return True

        error_text = str(exc).lower()

        quota_indicators = (
            "429",
            "resource_exhausted",
            "quota exceeded",
            "quota has been exhausted",
            "rate limit",
            "ratelimit",
            "too many requests",
            "free_tier_requests",
        )

        return any(
            indicator in error_text
            for indicator in quota_indicators
        )

    @staticmethod
    def _is_server_error(
        exc: Exception,
    ) -> bool:

        status_code = getattr(
            exc,
            "code",
            None,
        )

        if (
            isinstance(status_code, int)
            and 500 <= status_code < 600
        ):
            return True

        error_text = str(exc).lower()

        return any(
            indicator in error_text
            for indicator in (
                "503",
                "unavailable",
                "service unavailable",
                "internal server error",
                "deadline exceeded",
                "temporarily unavailable",
            )
        )

    @staticmethod
    def _generation_config() -> types.GenerateContentConfig:
        return types.GenerateContentConfig(
            max_output_tokens=256,
            thinking_config=types.ThinkingConfig(
                thinking_level="minimal",
            ),
            automatic_function_calling=(
                types.AutomaticFunctionCallingConfig(
                    disable=True,
                )
            ),
        )

    @staticmethod
    def _extract_text(response: object) -> str:
        text = getattr(
            response,
            "text",
            None,
        )

        if not text or not text.strip():
            raise LLMServiceUnavailableError(
                "Gemini returned an empty response."
            )

        return text.strip()

    async def generate(
        self,
        prompt: str,
    ) -> str:

        try:
            response = (
                await self.client.aio.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=self._generation_config(),
                )
            )

        except ClientError as exc:
            if self._is_quota_error(exc):
                raise LLMServiceUnavailableError(
                    "Gemini API quota has been exhausted. "
                    "Please retry after the quota resets."
                ) from exc

            raise LLMConfigurationError(
                f"Gemini API rejected the request: {exc}"
            ) from exc

        except ServerError as exc:
            raise LLMServiceUnavailableError(
                "Gemini service is temporarily unavailable. "
                "Please retry later."
            ) from exc

        except Exception as exc:
            raise LLMServiceUnavailableError(
                "The language model is temporarily unavailable."
            ) from exc

        return self._extract_text(response)

    async def generate_stream(
        self,
        prompt: str,
    ) -> AsyncIterator[str]:
        """Stream generated text chunks from Gemini."""

        try:
            response_stream = (
                await self.client.aio.models.generate_content_stream(
                    model=self.model,
                    contents=prompt,
                    config=self._generation_config(),
                )
            )

            emitted_text = False

            async for chunk in response_stream:
                text = getattr(
                    chunk,
                    "text",
                    None,
                )

                if text:
                    emitted_text = True
                    yield text

            if not emitted_text:
                raise LLMServiceUnavailableError(
                    "Gemini returned an empty response."
                )

        except ClientError as exc:
            if self._is_quota_error(exc):
                raise LLMServiceUnavailableError(
                    "Gemini API quota has been exhausted. "
                    "Please retry after the quota resets."
                ) from exc

            raise LLMConfigurationError(
                f"Gemini API rejected the request: {exc}"
            ) from exc

        except ServerError as exc:
            raise LLMServiceUnavailableError(
                "Gemini service is temporarily unavailable. "
                "Please retry later."
            ) from exc

        except LLMServiceUnavailableError:
            raise

        except Exception as exc:
            raise LLMServiceUnavailableError(
                "The language model is temporarily unavailable."
            ) from exc
