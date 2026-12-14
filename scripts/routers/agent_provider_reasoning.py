"""Narrow Agent configuration of an existing provider's model/reasoning, never credentials."""
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/agent", tags=["Agent API"])


class ReasoningRequest(BaseModel):
    provider_id: str
    model: str
    preset: Literal["low", "medium", "high", "xhigh", "max"]
    approved: bool = False


@router.post("/providers/reasoning")
def configure_reasoning(request: ReasoningRequest):
    from scripts.routers.config import update_provider_config
    from scripts.schemas.config import UpdateProviderConfigRequest
    from scripts.app_settings import API_PROVIDERS, config_manager
    from scripts.core.reasoning_policy import resolve_reasoning_parameters
    if not request.approved:
        raise HTTPException(409, "Model/reasoning configuration requires authorization")
    if request.provider_id not in API_PROVIDERS:
        raise HTTPException(400, "Unknown provider")
    # Persist using the application's validated configuration service; no URL/key changes.
    update_provider_config(UpdateProviderConfigRequest(provider_id=request.provider_id,
        selected_model=request.model, reasoning_builtin_enabled=True, reasoning_preset=request.preset))
    config = {**API_PROVIDERS[request.provider_id], "default_model": request.model,
              "reasoning_builtin_enabled": True, "reasoning_preset": request.preset}
    config["custom_parameters"] = config_manager.get_value("provider_config", {}).get(request.provider_id, {}).get("custom_parameters", {})
    resolution = resolve_reasoning_parameters(config)
    return {"provider_id": request.provider_id, "model": request.model,
            "reasoning_preset": resolution.effective_preset,
            "builtin_parameters": resolution.builtin_parameters, "effective_parameters": resolution.parameters,
            "paid_calls": False}
