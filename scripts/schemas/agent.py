from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from scripts.schemas.common import LanguageCode
from scripts.schemas.agent_language import AgentCustomLangConfig, validate_shell_targets


class AgentJobPlanRequest(BaseModel):
    project_id: str
    workflow: Literal["initial", "incremental"] = "initial"
    custom_source_path: Optional[str] = None
    expected_preview_fingerprint: Optional[str] = None
    target_lang_codes: List[LanguageCode] = Field(
        default_factory=lambda: [LanguageCode.ZH_CN]
    )
    api_provider: str = "lm_studio"
    model: str = "local-model"
    batch_size_limit: Optional[int] = None
    concurrency_limit: Optional[int] = Field(default=10, ge=1, le=100)
    rpm_limit: Optional[int] = 40
    use_resume: bool = False
    use_main_glossary: bool = True
    selected_glossary_ids: List[int] = Field(default_factory=list, max_length=100)
    translation_context_mode: Literal["none", "glossaries", "archive"] = "archive"
    context_release_id: Optional[str] = None
    stale_choice: Optional[str] = None
    stale_acknowledgement: Optional[Dict[str, Any]] = None
    embedded_workshop_enabled: bool = True
    dry_run: bool = False
    custom_lang_config: Optional[AgentCustomLangConfig] = None

    @model_validator(mode="after")
    def validate_shell(self):
        if self.workflow != "incremental" and (self.custom_source_path or self.expected_preview_fingerprint):
            raise ValueError("New source paths and preview fingerprints require workflow=incremental")
        validate_shell_targets(
            [code.value for code in self.target_lang_codes], self.custom_lang_config,
        )
        return self

    @field_validator("target_lang_codes", mode="before")
    @classmethod
    def normalize_target_languages(cls, value):
        if isinstance(value, str):
            value = [item.strip() for item in value.split(",") if item.strip()]
        if isinstance(value, list):
            return [
                LanguageCode.from_str(item) if isinstance(item, str) else item
                for item in value
            ]
        return value


class AgentRetryRequest(BaseModel):
    concurrency_limit: Optional[int] = Field(default=None, ge=1, le=100)


class AgentJobStartRequest(BaseModel):
    plan_id: str
    approved: bool = False


class AgentProjectInspectRequest(BaseModel):
    folder_path: str
    game_id: Optional[str] = None
    source_language: LanguageCode = LanguageCode.EN
    game_version: Optional[str] = Field(default=None, max_length=80)


class AgentProjectPlanRequest(BaseModel):
    name: str
    folder_path: str
    game_id: str
    source_language: LanguageCode = LanguageCode.EN
    import_mode: Literal["copy", "reference"] = "copy"
    game_version: Optional[str] = Field(default=None, max_length=80)

    @field_validator("source_language", mode="before")
    @classmethod
    def normalize_source_language(cls, value):
        if isinstance(value, str):
            return LanguageCode.from_str(value)
        return value


class AgentProjectCreateRequest(BaseModel):
    plan_id: str
    approved: bool = False


class AgentRepairRequest(BaseModel):
    approved: bool = False
    api_provider: Optional[str] = None
    api_model: Optional[str] = None
    batch_size_limit: Optional[int] = None
    concurrency_limit: Optional[int] = 1
    rpm_limit: Optional[int] = 40
    max_retries: Optional[int] = 3
    idempotency_key: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=128,
        description="Caller-stable key for safely retrying the same approved repair request.",
    )


class AgentExportRequest(BaseModel):
    approved: bool = False
    confirm_overwrite: bool = False
    output_folder_name: Optional[str] = None
    game_id: Optional[str] = None
    target_deploy_path: Optional[str] = None


class AgentProgress(BaseModel):
    completed_files: Optional[int] = None
    total_files: Optional[int] = None
    file_count_scope: str = "unavailable"
    current_batch: int = 0
    total_batches: int = 0
    percent: int = 0
    current_file: str = ""
    stage: str = ""
    successful_batches: int = 0
    failed_batches: int = 0


class AgentValidationSummary(BaseModel):
    errors: int = 0
    warnings: int = 0
    human_review_items: int = 0
    total: int = 0
    available: bool = False
    truncated: bool = False


class AgentJobResult(BaseModel):
    types: List[str] = Field(default_factory=list)
    output_paths: List[str] = Field(default_factory=list)
    summary: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentJobResponse(BaseModel):
    job_id: str
    project_id: Optional[str] = None
    parent_task_id: Optional[str] = None
    status: Literal[
        "queued",
        "running",
        "awaiting_approval",
        "cancelling",
        "completed",
        "partial_failed",
        "failed",
        "cancelled",
        "interrupted",
        "unknown",
    ]
    kind: str = "translation"
    progress: AgentProgress = Field(default_factory=AgentProgress)
    validation: AgentValidationSummary = Field(
        default_factory=AgentValidationSummary
    )
    allowed_actions: List[str] = Field(default_factory=list)
    output_paths: List[str] = Field(default_factory=list)
    result: AgentJobResult = Field(default_factory=AgentJobResult)
    workflow_context: Dict[str, Any] = Field(default_factory=dict)
    message: Optional[str] = None
    recovery: Dict[str, Any] = Field(default_factory=dict)
    links: Dict[str, str] = Field(default_factory=dict)
    game_support: Dict[str, Any] = Field(default_factory=dict)


class AgentPlanResponse(BaseModel):
    plan_id: str
    status: Literal["awaiting_approval", "ready"]
    project_id: str
    dry_run: bool = False
    requires_approval: bool = True
    risk: Dict[str, Any] = Field(default_factory=dict)
    summary: str
    allowed_actions: List[str] = Field(default_factory=list)
    context_readiness: Dict[str, Any] = Field(default_factory=dict)
    translation: Dict[str, Any] = Field(default_factory=dict)
    game_support: Dict[str, Any] = Field(default_factory=dict)
    expires_at: str


class AgentProjectPlanResponse(BaseModel):
    plan_id: str
    status: Literal["awaiting_approval"]
    requires_approval: bool = True
    inspection: Dict[str, Any] = Field(default_factory=dict)
    risk: Dict[str, Any] = Field(default_factory=dict)
    summary: str
    allowed_actions: List[str] = Field(default_factory=list)
    expires_at: str


class AgentProjectSummary(BaseModel):
    source_path: Optional[str] = None
    project_id: str
    name: str
    game_id: str
    source_language: str
    game_version: Optional[str] = None
    status: str
    file_count: int = 0
    file_status_counts: Dict[str, int] = Field(default_factory=dict)
    validation: AgentValidationSummary = Field(
        default_factory=AgentValidationSummary
    )
    allowed_actions: List[str] = Field(default_factory=list)
    game_support: Dict[str, Any] = Field(default_factory=dict)
