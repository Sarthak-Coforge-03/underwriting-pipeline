from pathlib import Path
from typing import get_args

from anthropic import AnthropicFoundry

from underwriting_pipeline.config import LlmProvider, Settings
from underwriting_pipeline.llm.factory import (
    ADAPTER_BUILDER_BY_PROVIDER,
    build_llm_adapter,
)

FAKE_FOUNDRY_BASE_URL = "https://example-resource.services.ai.azure.com/anthropic"
FAKE_API_KEY = "test-key-not-real"


def test_every_configurable_provider_has_an_adapter_builder() -> None:
    """Each LLM_PROVIDER value the settings accept has a builder, so none fails at startup."""
    configurable_providers = set(get_args(LlmProvider))

    assert set(ADAPTER_BUILDER_BY_PROVIDER) == configurable_providers


def test_build_llm_adapter_foundry_provider_uses_foundry_client_and_model(
    project_folder: Path,
) -> None:
    """LLM_PROVIDER=anthropic_foundry builds an adapter over an AnthropicFoundry client for LLM_MODEL."""
    settings = Settings(
        llm_provider="anthropic_foundry",
        llm_model="claude-opus-5-5-fast",
        anthropic_foundry_base_url=FAKE_FOUNDRY_BASE_URL,
        anthropic_foundry_api_key=FAKE_API_KEY,
    )

    adapter = build_llm_adapter(settings)

    assert (type(adapter.client), adapter.model_id) == (
        AnthropicFoundry,
        "claude-opus-5-5-fast",
    )
