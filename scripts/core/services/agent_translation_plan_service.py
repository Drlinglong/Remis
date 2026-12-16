"""Focused orchestration for Agent-owned initial and incremental translation plans."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from scripts.schemas.agent import AgentJobPlanRequest, AgentPlanResponse
from scripts.schemas.agent_language import language_plan_details
from scripts.core.services.translation_context_readiness_service import TranslationContextModeResolution
from scripts.core.services.translation_recovery_service import TranslationRecoveryService
from scripts.core.services.agent_incremental_plan_service import (
    preview_for_request, bind_incremental_preview, create_incremental_dry_plan,
)
from scripts.core.services.agent_incremental_preview_service import UnsupportedIncrementalShellError


@dataclass(frozen=True)
class AgentTranslationPlanError(RuntimeError):
    status_code: int
    code: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)


def translation_run_risk(api_provider, local_provider_ids, *, dry_run=False):
    return {
        "writes_output": not dry_run,
        "sends_text_to_configured_provider": not dry_run,
        "may_use_paid_api": not dry_run and api_provider not in local_provider_ids,
    }


def resolve_agent_retry_checkpoint(
    repository: Any, *, task_id: str, project_id: str,
) -> dict[str, Any]:
    """Return the persisted checkpoint lineage required by an Agent retry."""

    if repository is None:
        raise ValueError("Task persistence is unavailable for checkpoint retry")
    recovery_service = TranslationRecoveryService(repository)
    recovery_service.require_resumable_identity(task_id)
    checkpoint = recovery_service.inspect(project_id).get("checkpoint") or {}
    checkpoint_revision = checkpoint.get("revision")
    if checkpoint_revision is None:
        raise ValueError("Checkpoint revision is unavailable; refresh recovery before retrying")
    return {
        "use_resume": True,
        "resume_from_task_id": task_id,
        "expected_checkpoint_revision": int(checkpoint_revision),
    }


async def _resolve_agent_context(request, execution_args, plan, readiness_service):
    resolver = getattr(readiness_service, "resolve_mode", None)
    resolution = None
    if callable(resolver):
        resolution = await resolver(
            request.project_id,
            execution_args["translation_context_mode"],
            plan.get("inspection"),
            requested_release_id=request.context_release_id,
            stale_choice=request.stale_choice,
            stale_acknowledgement=request.stale_acknowledgement,
        )
    if not isinstance(resolution, TranslationContextModeResolution):
        context_readiness = await readiness_service.inspect(
            request.project_id,
            execution_args["translation_context_mode"],
            plan.get("inspection"),
            requested_release_id=request.context_release_id,
        )
        resolution = TranslationContextModeResolution(
            execution_args["translation_context_mode"],
            execution_args["translation_context_mode"],
            context_readiness,
        )
    return resolution, resolution.readiness or await readiness_service.inspect(
        request.project_id,
        execution_args["translation_context_mode"],
        plan.get("inspection"),
        requested_release_id=request.context_release_id,
    )


def _game_plan_support(request, plan):
    from scripts.core.services.game_language_policy import supports_incremental_shell
    from scripts.core.services.game_support_service import get_game_support, inspect_game_support
    inspection = plan.get("inspection") or {}
    game_id = inspection.get("game_id")
    support = get_game_support(game_id) if game_id else {}
    if game_id and request.custom_lang_config and (
        support.get("shell_languages_supported") is False
        or (request.workflow == "incremental" and not supports_incremental_shell(game_id))
    ):
        raise AgentTranslationPlanError(400, "unsupported_shell_language", "This game/workflow does not support Paradox shell-language configuration.")
    if request.workflow == "incremental" and request.use_resume:
        raise AgentTranslationPlanError(409, "incremental_resume_unsupported", "Create a fresh incremental plan; task-owned checkpoint resume is unavailable.")
    if game_id and support.get("output_kind") in {"independent_translation_mod", "csv_files"} and inspection.get("source_path"):
        support = inspect_game_support(
            game_id,
            inspection["source_path"],
            inspection.get("source_language", "en"),
            inspection.get("game_version"),
        )
        if not request.dry_run and (support["has_blocking_diagnostics"] or not support["recognized_resource_count"]):
            raise AgentTranslationPlanError(409, "game_resources_blocked", "Resolve blocking game resource diagnostics before translation.", {"game_support": support})
    return support


async def _preview_incremental_request(request):
    if request.workflow != "incremental":
        return None
    _game_plan_support(request, {})
    try:
        return await preview_for_request(request)
    except UnsupportedIncrementalShellError as exc:
        raise AgentTranslationPlanError(400, "unsupported_shell_language", str(exc)) from exc
    except (ValueError, FileNotFoundError) as exc:
        raise AgentTranslationPlanError(400, "incremental_preview_invalid", str(exc)) from exc


def _require_provider(request, api_providers, key_resolver):
    provider = api_providers.get(request.api_provider)
    if provider is None:
        raise AgentTranslationPlanError(400, "invalid_provider", "Unknown API provider")
    env_name = provider.get("api_key_env")
    if env_name and not provider.get("api_key_optional") and not key_resolver(request.api_provider, env_name):
        raise AgentTranslationPlanError(
            409,
            "provider_setup_required",
            (
                f"{provider.get('name') or request.api_provider} requires an API key. "
                "Configure it in Remis Settings > API Settings. If the user does not "
                "know what an API key is, explain it before continuing."
            ),
        )


async def build_agent_translation_plan(
    request: AgentJobPlanRequest,
    *,
    api_providers: dict[str, dict[str, Any]],
    key_resolver: Callable[[str, str], str | None],
    plan_factory: Callable[..., Awaitable[dict[str, Any]]],
    readiness_service: Any,
    registry: Any,
    local_provider_ids: set[str],
) -> AgentPlanResponse:
    preview = await _preview_incremental_request(request)
    if preview is not None and request.dry_run:
        return create_incremental_dry_plan(request, preview, registry)
    _require_provider(request, api_providers, key_resolver)
    try:
        plan = await plan_factory(
            project_id=request.project_id,
            target_lang_codes=[
                item.value if hasattr(item, "value") else str(item)
                for item in request.target_lang_codes
            ],
            api_provider=request.api_provider,
            model=request.model,
            batch_size_limit=request.batch_size_limit,
            concurrency_limit=request.concurrency_limit,
            rpm_limit=request.rpm_limit,
            use_resume=request.use_resume,
            use_main_glossary=request.use_main_glossary,
            translation_context_mode=request.translation_context_mode,
            context_release_id=request.context_release_id,
            stale_choice=request.stale_choice,
            stale_acknowledgement=request.stale_acknowledgement,
            embedded_workshop_enabled=request.embedded_workshop_enabled,
            custom_lang_config=request.custom_lang_config,
        )
    except ValueError as exc:
        message = str(exc)
        code = "project_not_found" if "Project not found" in message else "invalid_request"
        raise AgentTranslationPlanError(
            404 if code == "project_not_found" else 400,
            code,
            message,
        ) from exc

    if preview is not None:
        bind_incremental_preview(plan, preview)
    game_support = _game_plan_support(request, plan)
    execution_args = {**plan["execution_args"], "workflow": request.workflow}
    if request.selected_glossary_ids:
        from scripts.shared.services import glossary_manager
        available = await glossary_manager.get_available_glossaries(plan["inspection"]["game_id"])
        if set(request.selected_glossary_ids) - {g["glossary_id"] for g in available}:
            raise AgentTranslationPlanError(400, "invalid_glossary", "Select existing glossaries for this game")
        execution_args["selected_glossary_ids"] = list(dict.fromkeys(request.selected_glossary_ids))
    execution_args.setdefault("translation_context_mode", request.translation_context_mode)
    context_resolution, context_readiness = await _resolve_agent_context(
        request, execution_args, plan, readiness_service,
    )
    if context_resolution.requires_user_choice:
        raise AgentTranslationPlanError(
            409,
            "context_release_stale_choice_required",
            context_resolution.user_message or "Choose how to handle the stale archive.",
            {"context_readiness": context_readiness, "warning": context_resolution.warning},
        )
    execution_args["translation_context_mode"] = context_resolution.effective_mode
    execution_args["context_release_id"] = request.context_release_id
    execution_args["stale_choice"] = request.stale_choice
    execution_args["stale_acknowledgement"] = request.stale_acknowledgement
    stale_acknowledged = (
        context_readiness.get("archive", {}).get("readiness", {}).get("reason_code")
        == "context_release_stale"
        and request.stale_acknowledgement is not None
    )
    if not request.dry_run and not context_readiness["can_start"] and not stale_acknowledged and context_resolution.effective_mode == "archive":
        raise AgentTranslationPlanError(
            409,
            "project_context_not_ready",
            "The requested translation context is not ready for translation.",
            {"context_readiness": context_readiness},
        )

    summary = (
        "Read-only readiness check. No model call or localization output will be written."
        if request.dry_run
        else "Translate the selected project with the chosen model and save the translations in Remis."
    )
    if context_readiness["status"] == "attention_required":
        summary += " Context readiness contains review warnings."
    record = registry.create_plan(
        project_id=request.project_id,
        execution_args=execution_args,
        dry_run=request.dry_run,
        summary=summary,
    )
    return AgentPlanResponse(
        plan_id=record["plan_id"],
        status="ready" if request.dry_run else "awaiting_approval",
        project_id=request.project_id,
        dry_run=request.dry_run,
        requires_approval=not request.dry_run,
        risk={
            **translation_run_risk(request.api_provider, local_provider_ids, dry_run=request.dry_run),
            "overwrites_existing_output": False,
            "exports_to_game_directory": False,
            "context_readiness_attention": context_readiness["status"] != "ready",
        },
        summary=summary,
        allowed_actions=["start_dry_run"] if request.dry_run else ["approve_start"],
        context_readiness=context_readiness,
        translation={**language_plan_details(execution_args), "workflow": request.workflow,
                     "selected_glossary_ids": execution_args.get("selected_glossary_ids", []),
                     **({"incremental_preview": preview} if preview is not None else {})},
        game_support=game_support,
        expires_at=record["expires_at"],
    )


async def create_retry_plan(factory, project_id, args, checkpoint, *, concurrency_limit=None):
    """Retain translation context while allowing an explicit scheduling override."""
    fields = ("target_lang_codes", "custom_lang_config", "api_provider", "model",
              "batch_size_limit", "concurrency_limit", "rpm_limit", "use_main_glossary",
              "translation_context_mode", "context_release_id", "stale_choice", "stale_acknowledgement")
    parameters = {key: args[key] for key in fields if key in args}
    if concurrency_limit is not None:
        parameters["concurrency_limit"] = concurrency_limit
    plan = await factory(project_id=project_id, **parameters, **checkpoint,
        embedded_workshop_enabled=args.get("embedded_workshop", {}).get("enabled", True))
    plan["execution_args"]["selected_glossary_ids"] = list(args.get("selected_glossary_ids", []))
    if "embedded_workshop" in args:
        plan["execution_args"]["embedded_workshop"] = dict(args["embedded_workshop"])
    return plan
