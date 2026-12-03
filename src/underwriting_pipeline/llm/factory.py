"""Builds the LLM adapter named by the LLM_PROVIDER setting.

Not cached: the entry point (CLI, graph) builds one adapter per run and passes it
to the agents, which only ever see the LlmAdapter port.

To add a provider: write a builder below, add it to ADAPTER_BUILDER_BY_PROVIDER, and
add its name to LlmProvider in config.py. A provider from another vendor also needs
its own LlmAdapter subclass, next to anthropic_adapter.py.
"""

from collections.abc import Callable

import anthropic
from pydantic import SecretStr

from underwriting_pipeline.config import LlmProvider, Settings
from underwriting_pipeline.llm.anthropic_adapter import (
    SDK_MAX_RETRIES,
    TIMEOUT_SECONDS,
    AnthropicAdapter,
)
from underwriting_pipeline.llm.port import LlmAdapter


def build_llm_adapter(settings: Settings) -> LlmAdapter:
    """Build a new adapter for the configured provider and model.

    Args:
        settings: llm_provider picks the builder; the builder reads its own credentials.

    Returns:
        A new LlmAdapter, e.g. an AnthropicAdapter over an AnthropicFoundry client.

    Raises:
        anthropic.AnthropicError: if the chosen provider's API key isn't configured.
        ValueError: if the Foundry endpoint isn't configured.
    """
    build_adapter = ADAPTER_BUILDER_BY_PROVIDER[settings.llm_provider]
    return build_adapter(settings)


def _build_anthropic_foundry_adapter(settings: Settings) -> LlmAdapter:
    """Build an adapter for Claude on Microsoft Foundry.

    Args:
        settings: anthropic_foundry_base_url, anthropic_foundry_api_key and llm_model
            (the deployment name). A None value falls back to the SDK's own
            ANTHROPIC_FOUNDRY_* environment variable.

    Returns:
        An AnthropicAdapter over an AnthropicFoundry client.
    """
    foundry_client = anthropic.AnthropicFoundry(
        api_key=_reveal_secret(settings.anthropic_foundry_api_key),
        base_url=settings.anthropic_foundry_base_url,
        max_retries=SDK_MAX_RETRIES,
        timeout=TIMEOUT_SECONDS,
    )
    return AnthropicAdapter(foundry_client, settings.llm_model)


def _reveal_secret(secret: SecretStr | None) -> str | None:
    """Return a SecretStr's plain value for an SDK constructor, or None if unset.

    Args:
        secret: a pydantic SecretStr, or None.

    Returns:
        The secret's value, or None.
    """
    if secret is None:
        return None
    return secret.get_secret_value()


ADAPTER_BUILDER_BY_PROVIDER: dict[LlmProvider, Callable[[Settings], LlmAdapter]] = {
    "anthropic_foundry": _build_anthropic_foundry_adapter,
}
