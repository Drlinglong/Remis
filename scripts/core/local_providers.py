"""Shared catalog and model inventory format for local OpenAI-compatible servers."""

DISCOVERABLE_LOCAL_PROVIDERS = frozenset({"strata", "basalt"})
LOCAL_OPENAI_PROVIDERS = DISCOVERABLE_LOCAL_PROVIDERS | {
    "lm_studio", "vllm", "koboldcpp", "oobabooga", "text-generation-webui",
}


def local_model_ids(payload: object) -> list[str]:
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("Expected an OpenAI-compatible model list.")
    return list(dict.fromkeys(
        row["id"].strip()
        for row in rows
        if isinstance(row, dict) and isinstance(row.get("id"), str) and row["id"].strip()
    ))
