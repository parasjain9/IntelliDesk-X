from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings


class LLMConfigurationError(Exception):
    """Raised when LLM provider configuration is missing or invalid."""


class LLMTimeoutError(Exception):
    """Raised when the LLM provider request exceeds the configured timeout."""


class LLMAuthenticationError(Exception):
    """Raised when the LLM provider rejects authentication credentials."""


class LLMProviderError(Exception):
    """Raised when the LLM provider fails or returns an invalid response."""


@dataclass(frozen=True)
class LLMProviderConfig:
    """Validated runtime configuration for an OpenAI-compatible LLM endpoint."""

    api_key: str
    base_url: str
    model: str
    timeout: float
    max_tokens: int
    temperature: float


def load_llm_config() -> LLMProviderConfig:
    """Load and validate OpenAI-compatible LLM configuration from settings."""
    settings = get_settings()

    api_key = (settings.llm_api_key or "").strip()
    if not api_key:
        raise LLMConfigurationError("LLM_API_KEY environment variable must be set.")

    base_url = settings.llm_base_url.strip().rstrip("/")
    if not (base_url.startswith("http://") or base_url.startswith("https://")):
        raise LLMConfigurationError("LLM_BASE_URL must start with http:// or https://.")

    model = settings.llm_model.strip()
    if not model:
        raise LLMConfigurationError("LLM_MODEL must be non-empty.")

    if settings.llm_timeout <= 0:
        raise LLMConfigurationError("LLM_TIMEOUT must be greater than 0.")
    if settings.llm_max_tokens < 1:
        raise LLMConfigurationError("LLM_MAX_TOKENS must be at least 1.")
    if not (0.0 <= settings.llm_temperature <= 2.0):
        raise LLMConfigurationError("LLM_TEMPERATURE must be between 0.0 and 2.0.")

    return LLMProviderConfig(
        api_key=api_key,
        base_url=base_url,
        model=model,
        timeout=settings.llm_timeout,
        max_tokens=settings.llm_max_tokens,
        temperature=settings.llm_temperature,
    )


class OpenAICompatibleLLMAdapter:
    """Async HTTP adapter for OpenAI-compatible /chat/completions APIs."""

    def __init__(
        self,
        config: LLMProviderConfig | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._explicit_config = config
        self._transport = transport

    @property
    def model_name(self) -> str:
        """Return configured model identifier without exposing credentials."""
        if self._explicit_config is not None:
            return self._explicit_config.model
        return get_settings().llm_model

    def _get_validated_config(self) -> LLMProviderConfig:
        if self._explicit_config is not None:
            return self._explicit_config
        return load_llm_config()

    async def generate_response(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> str:
        """Send a chat completion request asynchronously and return text content."""
        config = self._get_validated_config()
        endpoint = f"{config.base_url}/chat/completions"

        # Never log headers or API keys.
        headers = {
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
        }

        try:
            async with httpx.AsyncClient(
                timeout=config.timeout,
                transport=self._transport,
            ) as client:
                response = await client.post(endpoint, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise LLMTimeoutError("LLM provider request timed out.") from exc
        except httpx.HTTPError as exc:
            raise LLMProviderError("Unable to reach LLM provider.") from exc

        if response.status_code in (401, 403):
            raise LLMAuthenticationError("LLM provider authentication failed.")
        if response.status_code >= 400:
            raise LLMProviderError(
                f"LLM provider returned HTTP {response.status_code}."
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMProviderError("LLM provider returned invalid JSON.") from exc

        return _parse_completion_content(data)


def _parse_completion_content(data: Any) -> str:
    """Safely extract message content from an OpenAI-compatible response."""
    if not isinstance(data, dict):
        raise LLMProviderError("Unexpected LLM response structure.")

    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LLMProviderError("LLM response contained no choices.")

    first_choice = choices[0]
    if not isinstance(first_choice, dict):
        raise LLMProviderError("LLM response choice entry is malformed.")

    message = first_choice.get("message")
    if not isinstance(message, dict):
        raise LLMProviderError("LLM response message entry is missing.")

    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise LLMProviderError("LLM response content is empty or invalid.")

    return content.strip()


def get_llm_adapter() -> OpenAICompatibleLLMAdapter:
    """FastAPI dependency returning an OpenAI-compatible LLM adapter."""
    return OpenAICompatibleLLMAdapter()
