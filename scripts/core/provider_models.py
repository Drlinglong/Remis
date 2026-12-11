"""Resolve model IDs that have a replacement in a built-in provider catalog."""


def resolve_model_id(provider_config: dict, model_id: str | None) -> str | None:
    replacements = provider_config.get("model_replacements", {})
    return replacements.get(model_id, model_id)
