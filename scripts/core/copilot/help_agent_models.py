"""Provider factory for the Remis PydanticAI Help Copilot."""

from __future__ import annotations

from typing import Any

from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.models.google import GoogleModel, GoogleModelSettings
from pydantic_ai.models.openai import (
    OpenAIChatModel,
    OpenAIChatModelSettings,
    OpenAIResponsesModel,
    OpenAIResponsesModelSettings,
)
from pydantic_ai.models.openrouter import OpenRouterModel, OpenRouterModelSettings
from pydantic_ai.providers.anthropic import AnthropicProvider
from pydantic_ai.providers.google import GoogleProvider
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.openrouter import OpenRouterProvider

from scripts.app_settings import API_PROVIDERS, config_manager, get_api_key
from scripts.core.copilot.settings import pydantic_reasoning_settings
from scripts.core.chat_request_policy import prepare_model_settings
from scripts.core.gemini_request_config import gemini_sdk_config
from scripts.core.local_providers import DISCOVERABLE_LOCAL_PROVIDERS
from scripts.core.services.provider_runtime import ProviderRuntimeSnapshot


class _CopilotGoogleModel(GoogleModel):
    async def _build_content_and_config(self, messages, model_settings, model_request_parameters):
        contents, config = await super()._build_content_and_config(
            messages, model_settings, model_request_parameters
        )
        return contents, gemini_sdk_config(config)

    async def count_tokens(self, messages, model_settings, model_request_parameters):
        # Gemini's countTokens endpoint has no generationConfig.
        settings = dict(model_settings or {})
        settings.pop("google_thinking_config", None)
        return await super().count_tokens(messages, settings, model_request_parameters)


def supports_pydantic_help_agent(provider: str) -> bool:
    """Every configured Remis provider enters the tool-agent path."""
    return provider in API_PROVIDERS


def _provider_config(
    provider: str,
    model_name: str | None,
    provider_runtime: ProviderRuntimeSnapshot | None = None,
) -> tuple[dict[str, Any], str, str, str]:
    config = dict(API_PROVIDERS.get(provider, {}))
    if provider_runtime is not None:
        runtime_config = dict(provider_runtime.config)
        base_url = str(runtime_config.get("base_url") or runtime_config.get("api_url") or "")
        requested_model = (
            provider_runtime.model_id
            or model_name
            or runtime_config.get("default_model")
        )
        selected_model = _require_local_model(provider, requested_model)
        env_name = str(config.get("api_key_env") or "")
        requires_key = env_name and not config.get("api_key_optional")
        api_key = provider_runtime.api_key or ("local-no-key-required" if not requires_key else "")
        if requires_key and not api_key:
            raise RuntimeError(f"provider_not_configured: {provider} API key is not configured")
        return runtime_config, base_url, selected_model, api_key
    overrides = config_manager.get_value("provider_config", {}).get(provider, {}) or {}
    base_url = str(overrides.get("api_url") or config.get("base_url") or "")
    requested_model = model_name or overrides.get("selected_model") or config.get("default_model")
    selected_model = _require_local_model(provider, requested_model)
    env_name = str(config.get("api_key_env") or "")
    api_key = get_api_key(provider, env_name) if env_name else None
    if env_name and not config.get("api_key_optional") and not api_key:
        raise RuntimeError(f"provider_not_configured: {provider} API key is not configured")
    return config, base_url, selected_model, api_key or "local-no-key-required"


def _require_local_model(provider: str, model: str | None) -> str:
    if provider in DISCOVERABLE_LOCAL_PROVIDERS and not model:
        raise RuntimeError(f"provider_not_configured: select a discovered model for {provider}")
    return str(model or "local-model")


def _model(provider: str, base_url: str, model_name: str, api_key: str):
    if provider == "openrouter":
        return OpenRouterModel(
            model_name,
            provider=OpenRouterProvider(
                api_key=api_key,
                app_url="https://github.com/Drlinglong/Remis",
                app_title="Remis",
            ),
        ), OpenRouterModelSettings
    if provider == "anthropic":
        return AnthropicModel(
            model_name, provider=AnthropicProvider(api_key=api_key, base_url=base_url or None)
        ), AnthropicModelSettings
    if provider == "gemini":
        return _CopilotGoogleModel(
            model_name, provider=GoogleProvider(api_key=api_key)
        ), GoogleModelSettings
    if provider == "ollama":
        return OpenAIChatModel(
            model_name, provider=OllamaProvider(base_url=base_url or None)
        ), OpenAIChatModelSettings
    if provider in {"lm_studio", "openai"}:
        return OpenAIResponsesModel(
            model_name, provider=OpenAIProvider(base_url=base_url or None, api_key=api_key)
        ), OpenAIResponsesModelSettings
    return OpenAIChatModel(
        model_name, provider=OpenAIProvider(base_url=base_url or None, api_key=api_key)
    ), OpenAIChatModelSettings


def build_help_model(
    provider: str,
    model_name: str | None,
    reasoning_override: dict[str, Any] | None,
    *,
    provider_runtime: ProviderRuntimeSnapshot | None = None,
):
    """Create a provider-native or OpenAI-compatible tool model and common settings."""
    provider_config, base_url, selected_model, api_key = _provider_config(
        provider,
        model_name,
        provider_runtime,
    )
    model, settings_type = _model(provider, base_url, selected_model, api_key)
    reasoning = pydantic_reasoning_settings(
        provider=provider,
        model=selected_model,
        enabled=bool((reasoning_override or {}).get("reasoning_builtin_enabled")),
        preset=str((reasoning_override or {}).get("reasoning_preset") or "medium"),
        provider_config=provider_config,
    )
    common_settings: dict[str, Any] = {
        "max_tokens": 1200,
        "timeout": 90,
        "parallel_tool_calls": True,
    }
    if provider not in {"openai", "openrouter"}:
        common_settings["temperature"] = 0.1
    settings = settings_type(**prepare_model_settings(
        provider, selected_model, {**common_settings, **reasoning},
    ))
    return model, settings, selected_model
