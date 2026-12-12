# scripts/core/base_handler.py
import asyncio
import copy
import json
import time
import logging
from abc import ABC, abstractmethod

from scripts.utils import i18n
from scripts.app_settings import MAX_RETRIES, FALLBACK_FORMAT_PROMPT, APP_DATA_DIR
from scripts.core.parallel_types import BatchTask
from scripts.utils.punctuation_handler import generate_punctuation_prompt
from scripts.core.glossary_manager import glossary_manager
from scripts.utils.structured_parser import parse_response
from scripts.utils.text_clean import normalize_model_output
from scripts.core.translation_input_encoding import (
    SOURCE_VALUE_ENCODING_NOTE, decode_single_text_response, encode_source_value,
)
from scripts.core.translation_output_contract import call_batch_with_contract
from scripts.utils.localization_commands import build_command_prompt_part
from scripts.core.prompt_manager import prompt_manager
from scripts.core.vic3_country_adjective_context import prompt_policy
from scripts.core.provider_errors import (
    classify_provider_fatal_error, provider_failure_task_fields, raise_safe_provider_fatal_error,
)


def _build_numbered_input(task: BatchTask, chunk: list[str]):
    semantic_hints = getattr(task.file_task, "semantic_hints", [])
    batch_hints = semantic_hints[task.start_index:task.end_index]
    if len(batch_hints) != len(chunk):
        batch_hints = [None] * len(chunk)
    encoded_chunk = [encode_source_value(text) for text in chunk]
    if not any(batch_hints):
        numbered = "\n".join(
            f"{index + 1}. {text}"
            for index, text in enumerate(encoded_chunk)
        )
        return numbered, batch_hints
    numbered = "\n".join(
        (
            f'{index + 1}. Semantic hint: "{hint}"; Source value: {text}'
            if hint
            else f"{index + 1}. Source value: {text}"
        )
        for index, (text, hint) in enumerate(zip(encoded_chunk, batch_hints))
    )
    return numbered, batch_hints


def _build_language_policy_part(target_lang: str, hints: list[str | None]) -> str:
    language_policy = prompt_policy(target_lang, hints)
    if not language_policy:
        return ""
    return (
        "\nTARGET-LANGUAGE MORPHOLOGY POLICY:\n"
        f"{language_policy}\n"
        "Apply this policy only to entries carrying matching semantic metadata. "
        "Do not echo the metadata or change the value-only JSON output contract.\n"
    )


class BaseApiHandler(ABC):
    NEMOTRON_CASCADE_MODELS = {"nemotron-cascade-2-30b-a3b"}

    """【基类】API Handler 抽象基类，封装通用逻辑。"""

    def __init__(
        self,
        provider_name: str,
        model_id: str = None,
        reasoning_override: dict | None = None,
        provider_config_snapshot: dict | None = None,
        api_key_override: str | None = None,
    ):
        """
        通用的构造函数。
        """
        self.provider_name = provider_name
        self.model_id = model_id
        self.reasoning_override = reasoning_override or {}
        self._provider_config_snapshot = (
            copy.deepcopy(provider_config_snapshot)
            if provider_config_snapshot is not None
            else None
        )
        self._api_key_override = api_key_override
        self.logger = logging.getLogger(self.__class__.__name__)
        self._model_call_records = []
        self.client = self.initialize_client()

    def _record_model_response(self, response) -> None:
        """Retain bounded provider usage metadata for the owning workflow."""

        response_mapping = response if isinstance(response, dict) else {}
        usage = (
            response_mapping.get("usage")
            or response_mapping.get("usage_metadata")
            or getattr(response, "usage", None)
            or getattr(response, "usage_metadata", None)
        )
        if not usage and response_mapping:
            usage = {
                "prompt_tokens": response_mapping.get("prompt_eval_count"),
                "completion_tokens": response_mapping.get("eval_count"),
            }
        if hasattr(usage, "model_dump"):
            usage = usage.model_dump()
        elif usage is not None and not isinstance(usage, dict):
            try:
                usage = vars(usage)
            except TypeError:
                usage = {
                    key: getattr(usage, key, None)
                    for key in (
                        "prompt_tokens", "input_tokens", "prompt_token_count",
                        "completion_tokens", "output_tokens", "candidates_token_count",
                        "reasoning_tokens", "thoughts_token_count", "total_tokens",
                        "total_token_count", "cost", "completion_tokens_details",
                    )
                }
        usage = {key: value for key, value in dict(usage or {}).items() if value is not None}
        details = usage.get("completion_tokens_details") or {}
        if hasattr(details, "model_dump"):
            details = details.model_dump()
        record = {
            "model": (
                response_mapping.get("model")
                or getattr(response, "model", None)
                or getattr(response, "model_version", None)
            ),
            "input_tokens": self._first_usage_value(
                usage, "prompt_tokens", "input_tokens", "prompt_token_count"
            ),
            "output_tokens": self._first_usage_value(
                usage, "completion_tokens", "output_tokens", "candidates_token_count"
            ),
            "reasoning_tokens": self._first_usage_value(
                details if isinstance(details, dict) else {}, "reasoning_tokens"
            ) or self._first_usage_value(usage, "reasoning_tokens", "thoughts_token_count"),
            "total_tokens": self._first_usage_value(usage, "total_tokens", "total_token_count"),
            "cost": usage.get("cost"),
            "usage_reported": bool(usage),
        }
        if not record["total_tokens"] and usage:
            record["total_tokens"] = record["input_tokens"] + record["output_tokens"]
        records = getattr(self, "_model_call_records", None)
        if records is None:
            records = []
            self._model_call_records = records
        records.append(record)

    @staticmethod
    def _first_usage_value(usage, *keys):
        for key in keys:
            if usage.get(key) is not None:
                return int(usage[key])
        return 0

    def consume_model_call_records(self):
        stored = getattr(self, "_model_call_records", [])
        records = list(stored)
        stored.clear()
        return records

    def get_provider_config(self) -> dict:
        """
        获取提供商的配置，合并默认配置和用户覆盖配置。
        """
        provider_snapshot = getattr(self, "_provider_config_snapshot", None)
        if provider_snapshot is not None:
            resolved = copy.deepcopy(provider_snapshot)
            if self.model_id:
                resolved["default_model"] = self.model_id
            reasoning_override = getattr(self, "reasoning_override", None)
            if reasoning_override:
                resolved.update(reasoning_override)
            return resolved

        from scripts.app_settings import API_PROVIDERS
        from scripts.app_settings import config_manager
        from scripts.core.local_providers import DISCOVERABLE_LOCAL_PROVIDERS
        
        base_config = API_PROVIDERS.get(self.provider_name, {}).copy()
        user_overrides = config_manager.get_value("provider_config", {}).get(self.provider_name, {})
        
        # Merge user overrides
        if user_overrides:
            # Priority: 1. Request param (self.model_id), 2. User Override, 3. Base Default
            selected_model = self.model_id or user_overrides.get("selected_model")
            available_models = base_config.get("available_models", [])
            custom_models = user_overrides.get("models", [])
            
            # Use selected model only if it exists in the available list or is a custom model
            if selected_model:
                # If the model was explicitly passed as a request parameter (self.model_id),
                # always use it directly — the user knows what they're doing.
                if self.model_id:
                    base_config["default_model"] = self.model_id
                elif available_models:
                    # Only enforce list validation for models from user config overrides
                    if (
                        selected_model in available_models
                        or selected_model in custom_models
                    ):
                        base_config["default_model"] = selected_model
                    else:
                        self.logger.warning(f"Selected model '{selected_model}' for provider '{self.provider_name}' is not in available list. Falling back to default: {base_config.get('default_model')}")
                else:
                    # If available_models is empty (e.g. Local LLMs), accept any model name
                    base_config["default_model"] = selected_model

            if "api_url" in user_overrides and user_overrides["api_url"]:
                base_config["base_url"] = user_overrides["api_url"]
            if "prompt_prefix" in user_overrides:
                base_config["prompt_prefix"] = user_overrides.get("prompt_prefix") or ""
            if "system_prompt_suffix" in user_overrides:
                base_config["system_prompt_suffix"] = user_overrides.get("system_prompt_suffix") or ""
            for key in (
                "reasoning_builtin_enabled",
                "reasoning_preset",
                "custom_parameters",
            ):
                if key in user_overrides:
                    base_config[key] = user_overrides[key]
        elif self.model_id:
            # If no overrides but we have a request model, use it
            base_config["default_model"] = self.model_id
            
        if (self.provider_name in DISCOVERABLE_LOCAL_PROVIDERS and self.model_id
                and self.model_id != user_overrides.get("selected_model")):
            base_config["reasoning_builtin_enabled"] = False
        reasoning_override = getattr(self, "reasoning_override", None)
        if reasoning_override:
            base_config.update(reasoning_override)
        return base_config

    def _reasoning_request_parameters(self) -> dict:
        from scripts.core.reasoning_policy import resolve_reasoning_parameters

        provider_config = self.get_provider_config()
        resolution = resolve_reasoning_parameters(provider_config)
        if (
            resolution.effective_preset
            and resolution.effective_preset != resolution.selected_preset
        ):
            self.logger.warning(
                "Reasoning preset '%s' is unavailable for model '%s'; using '%s'.",
                resolution.selected_preset,
                self.model_id or provider_config.get("default_model"),
                resolution.effective_preset,
            )
        if resolution.overridden_paths:
            self.logger.info(
                "User custom parameters override built-in reasoning fields: %s",
                ", ".join(resolution.overridden_paths),
            )
        return resolution.parameters

    def _apply_reasoning_to_openai_kwargs(self, kwargs: dict) -> dict:
        parameters = self._reasoning_request_parameters()
        if not parameters:
            return kwargs
        existing_extra_body = kwargs.get("extra_body") or {}
        kwargs["extra_body"] = {**existing_extra_body, **parameters}
        return kwargs

    def _build_custom_global_prompt_part(self, existing_context: str = "") -> str:
        """Build persistent user instructions once, without duplicating UI defaults."""
        custom_prompt = (prompt_manager.get_custom_global_prompt() or "").strip()
        if not custom_prompt or custom_prompt in (existing_context or ""):
            return ""

        return (
            "\nPERSISTENT CUSTOM TRANSLATION INSTRUCTIONS:\n"
            f"{custom_prompt}\n"
            "Apply these instructions to translation choices, but never let them "
            "override required output formatting or protected-token rules.\n"
        )

    @abstractmethod
    def initialize_client(self):
        """【必须由子类实现】初始化并返回特定于该Provider的API客户端。"""
        pass

    @abstractmethod
    def _call_api(self, client: any, prompt: str) -> str:
        """【必须由子类实现】执行对特定API的调用并返回原始文本响应。"""
        pass

    async def generate_response(self, prompt: str) -> str:
        """Provide a unified async single-response API for workshop/fixer flows."""
        return await asyncio.to_thread(self._call_api, self.client, prompt)

    def _build_prompt(self, task: BatchTask) -> str:
        """
        【通用逻辑】根据任务构建完整的翻译提示。
        """
        chunk = task.texts
        source_lang = task.file_task.source_lang
        target_lang = task.file_task.target_lang
        game_profile = task.file_task.game_profile
        mod_context = task.file_task.mod_context
        batch_num = task.batch_index + 1

        numbered_list, batch_hints = _build_numbered_input(task, chunk)

        effective_target_lang_name = target_lang.get("custom_name", target_lang["name"]) if target_lang.get("is_shell") else target_lang["name"]

        # Use PromptManager to get the effective prompt (handling overrides)
        prompt_template = prompt_manager.get_effective_prompt(game_profile["id"])
        if not prompt_template:
            # Fallback if for some reason it's missing (shouldn't happen if game_profile is valid)
            prompt_template = game_profile.get("prompt_template", "")

        base_prompt = prompt_template.format(
            source_lang_name=source_lang["name"],
            target_lang_name=effective_target_lang_name,
        )
        context_prompt_part = (
            f"CRITICAL CONTEXT: The mod you are translating is '{mod_context}'. "
            "Use this information to ensure all translations are thematically appropriate.\n"
        )
        custom_global_prompt_part = self._build_custom_global_prompt_part(mod_context)

        glossary_prompt_part = ""
        # [DEBUG] Check glossary state before extraction
        loaded_glossary = glossary_manager.get_glossary_for_translation()
        if loaded_glossary:
            entry_count = len(loaded_glossary.get('entries', []))
            self.logger.info(f"[DEBUG-HANDLER] Glossary loaded with {entry_count} entries. Attempting extraction...")
            if entry_count == 0:
                self.logger.warning(f"[DEBUG-HANDLER] Glossary object exists but has 0 entries!")
        else:
            self.logger.info(f"[DEBUG-HANDLER] No glossary loaded (get_glossary_for_translation returned None).")

        if loaded_glossary:
            relevant_terms = glossary_manager.extract_relevant_terms(
                chunk, source_lang["code"], target_lang["code"]
            )
            if relevant_terms:
                glossary_prompt_part = glossary_manager.create_dynamic_glossary_prompt(
                    relevant_terms, source_lang["code"], target_lang["code"]
                ) + "\n\n"
                self.logger.info(i18n.t("batch_translation_glossary_injected", batch_num=batch_num, count=len(relevant_terms)))

        punctuation_prompt = generate_punctuation_prompt(
            source_lang["code"],
            target_lang["code"]
        )

        effective_format_prompt = prompt_manager.get_effective_format_prompt(game_profile["id"])
        
        if effective_format_prompt:
             format_prompt_part = effective_format_prompt.format(
                chunk_size=len(chunk),
                numbered_list=numbered_list
            )
        else:
            format_prompt_part = FALLBACK_FORMAT_PROMPT.format(
                chunk_size=len(chunk),
                numbered_list=numbered_list
            )

        punctuation_prompt_part = f"\nPUNCTUATION CONVERSION:\n{punctuation_prompt}\n" if punctuation_prompt else ""
        language_policy_part = _build_language_policy_part(
            target_lang["code"], batch_hints
        )
        source_context_prompt = self._build_source_context_prompt(task)
        release_context_prompt = self._build_context_release_prompt(task)
        command_reference_part = build_command_prompt_part(chunk, game_profile["id"], target_lang["code"])

        # Add a "Final Warning" section for Victoria 3 specifically
        final_warning = ""
        if game_profile["id"] == "victoria3":
            final_warning = (
                "\n🚨 FINAL MANDATORY REMINDER FOR VICTORIA 3:\n"
                "- DO NOT translate the label inside [Concept('key', 'Label')]. Keep it English.\n"
                "- DO NOT translate anything inside [SCOPE...].\n"
                "- Ensure the JSON format is strictly followed.\n"
            )

        prompt = (
            base_prompt
            + context_prompt_part
            + custom_global_prompt_part
            + glossary_prompt_part
            + language_policy_part
            + source_context_prompt
            + release_context_prompt
            + SOURCE_VALUE_ENCODING_NOTE
            + command_reference_part
            + format_prompt_part
            + punctuation_prompt_part
            + final_warning
        )
        return self._apply_model_prompt_adapter(prompt)

    @staticmethod
    def _build_source_context_prompt(task: BatchTask) -> str:
        if not task.context_entries:
            return ""

        context_lines = []
        for entry in task.context_entries:
            key = entry.get("key", "")
            source = encode_source_value(entry.get("source", ""))
            context_lines.append(f"- {key}: {source}")
        return (
            "\nSOURCE-ONLY NEIGHBOR CONTEXT:\n"
            "The following entries are context only. Do not translate them, do not include them in the output, "
            "and do not change the required output count.\n"
            + "\n".join(context_lines)
            + "\nEND SOURCE-ONLY NEIGHBOR CONTEXT\n"
        )

    @staticmethod
    def _build_context_release_prompt(task: BatchTask) -> str:
        if not task.context_summaries:
            return ""
        metadata = task.context_metadata
        metadata_line = json.dumps(
            {
                "context_release_id": metadata.get("context_release_id"),
                "source_snapshot_hash": metadata.get("source_snapshot_hash"),
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        lines = [
            "\nPROJECT CONTEXT RELEASE (context only; do not translate as output):",
            f"Release metadata: {metadata_line}",
            "Use the following effective published context to resolve terminology and narrative references. "
            "It does not change the required output count or key mapping.",
        ]
        for item in task.context_summaries:
            summary = json.dumps(
                item.get("summary", {}),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            lines.append(
                f"- {item.get('context_key', '')} ({item.get('aggregate_type', '')}): {summary}"
            )
        lines.append("END PROJECT CONTEXT RELEASE\n")
        return "\n".join(lines)

    def _call_batch_api(self, client: any, prompt: str, expected_count: int) -> str:
        """Provider hook for the batch output contract (native schema where supported)."""
        return call_batch_with_contract(self, client, prompt, expected_count)

    def _parse_response(
        self,
        response: str,
        original_texts: list[str],
        target_lang_code: str,
        game_profile: dict | None = None,
    ) -> list[str] | None:
        """
        【通用逻辑】调用结构化解析器来解析API响应。
        -   成功：返回翻译文本列表。
        -   失败：返回None，以触发上游的重试机制。
        """

        parsed_model = parse_response(
            response,
            target_lang=target_lang_code,
            preserve_newlines=(game_profile or {}).get("format_adapter_id") == "surviving_mars_csv",
        )
        if parsed_model:
            return parsed_model.translations
        return None

    def translate_batch(self, task: BatchTask) -> BatchTask:
        """
        【核心工作流】处理单个批次的翻译任务，包含重试逻辑。
        """
        prompt = self._build_prompt(task)
        batch_num = task.batch_index + 1
        start_time = time.time() # <--- 添加时间记录

        for attempt in range(MAX_RETRIES):
            try:
                # Apply global rate limiting
                from scripts.utils.rate_limiter import rate_limiter
                rate_limiter.wait()

                raw_response = self._call_batch_api(self.client, prompt, len(task.texts))
                translated_texts = self._parse_response(
                    raw_response,
                    task.texts,
                    task.file_task.target_lang["code"],
                    task.file_task.game_profile,
                )

                # Check for success: must not be None, must not be the original list, and length must match.
                if translated_texts is not None and translated_texts is not task.texts and len(translated_texts) == len(task.texts):
                    task.translated_texts = translated_texts
                    elapsed_time = time.time() - start_time # <--- 计算耗时
                    self.logger.info(i18n.t("batch_success", batch_num=batch_num, attempt=attempt + 1, elapsed_time=elapsed_time)) # <--- 传递参数
                    return task
                else:
                    self.logger.warning(
                        f"Response parsing failed for batch {batch_num} on attempt {attempt + 1}. "
                        f"Expected {len(task.texts)} items, got {len(translated_texts) if translated_texts else 0}."
                    )
                    raise ValueError("Response parsing failed, triggering retry.")

            except Exception as e:
                upstream_error_text = str(e)
                error_text = f"Provider request failed ({type(e).__name__})."
                fatal_error = classify_provider_fatal_error(
                    e,
                    provider=self.provider_name,
                )
                if fatal_error is not None:
                    error_text = provider_failure_task_fields(fatal_error)["attention_reason"]
                    self.logger.error("API call failed for batch %s: %s", batch_num, error_text)
                    task.warnings.append({
                        "type": "provider_fatal",
                        "batch_num": batch_num,
                        "attempt": attempt + 1,
                        "provider": self.provider_name,
                        "message": error_text,
                    })
                    raise_safe_provider_fatal_error(e, provider=self.provider_name)
                self.logger.error("API call failed for batch %s: %s", batch_num, error_text)
                warning_code = "api_error"
                if "context size has been exceeded" in upstream_error_text.lower() or "context length" in upstream_error_text.lower():
                    warning_code = "context_exceeded"
                task.warnings.append({
                    "type": warning_code,
                    "batch_num": batch_num,
                    "attempt": attempt + 1,
                    "provider": self.provider_name,
                    "message": error_text,
                })

                if attempt < MAX_RETRIES - 1:
                    # 429 速率限制：使用指数退避（等待时间远长于普通错误）
                    error_str = str(e).lower()
                    if "429" in error_str or "rate limit" in error_str or "too many requests" in error_str:
                        delay = 30 * (2 ** attempt)  # 30s, 60s, 120s ...
                        self.logger.warning(
                            f"Rate limit (429) hit for batch {batch_num}. "
                            f"Waiting {delay}s before retry {attempt + 1}/{MAX_RETRIES}..."
                        )
                    else:
                        delay = (attempt + 1) * 2  # 普通错误：2s, 4s, ...
                        self.logger.warning(i18n.t("retrying_batch", batch_num=batch_num, attempt=attempt + 1, max_retries=MAX_RETRIES, delay=delay))
                    time.sleep(delay)

        self.logger.error(f"Batch {batch_num} failed after {MAX_RETRIES} attempts. Falling back to original texts.")
        task.failed = True
        task.fell_back_to_source = True
        task.translated_texts = task.texts
        task.warnings.append({
            "type": "fallback_to_source",
            "batch_num": batch_num,
            "provider": self.provider_name,
            "message": "Batch failed after retries and fell back to source text.",
        })
        # We still return the task object so the aggregator can see it failed but has text
        return task

    def _build_single_text_prompt(self, text: str, task_description: str, mod_name: str, source_lang: dict, target_lang: dict, mod_context: str, game_profile: dict) -> str:
        """【通用逻辑】为单条文本构建专用的翻译提示。"""
        base_prompt = game_profile["single_prompt_template"].format(
            mod_name=mod_name,
            task_description=task_description,
            source_lang_name=source_lang["name"],
            target_lang_name=target_lang["name"],
        )

        glossary_prompt_part = ""
        if glossary_manager.get_glossary_for_translation():
            relevant_terms = glossary_manager.extract_relevant_terms(
                [text], source_lang["code"], target_lang["code"]
            )
            if relevant_terms:
                glossary_prompt_part = glossary_manager.create_dynamic_glossary_prompt(
                    relevant_terms, source_lang["code"], target_lang["code"]
                ) + "\n\n"

        punctuation_prompt = generate_punctuation_prompt(
            source_lang["code"],
            target_lang["code"]
        )

        prompt = (
            base_prompt
            + f"CRITICAL CONTEXT: The mod's theme is '{mod_context}'. Use this to ensure accuracy.\n"
            + self._build_custom_global_prompt_part(mod_context)
            + glossary_prompt_part
            + build_command_prompt_part([text], game_profile.get("id") or "", target_lang.get("code"))
            + "CRITICAL FORMATTING: Your response MUST ONLY contain the translated text. "
            "DO NOT include explanations, pinyin, or any other text.\n"
            'For example, if the input is "Flavor Pack", your output must be "风味包" and nothing else.\n\n'
            + (f"PUNCTUATION CONVERSION:\n{punctuation_prompt}\n\n" if punctuation_prompt else "")
            + "The source value is a JSON string literal; its quotes and \\n sequences are part of the text.\n"
            + f"Translate this: {encode_source_value(text)}"
        )
        return self._apply_model_prompt_adapter(prompt)

    def _apply_model_prompt_adapter(self, prompt: str) -> str:
        model_name = (self.model_id or self.get_provider_config().get("default_model") or "").strip().lower()
        prompt = self._apply_provider_prompt_controls(prompt)

        if model_name in self.NEMOTRON_CASCADE_MODELS:
            adapted = prompt.lstrip()
            if adapted.startswith("<think></think>"):
                return prompt
            return f"<think></think>\n{prompt}"

        return prompt

    def _apply_provider_prompt_controls(self, prompt: str) -> str:
        provider_config = self.get_provider_config()
        prompt_prefix = (provider_config.get("prompt_prefix") or "").strip()
        if not prompt_prefix:
            return prompt
        if prompt.lstrip().startswith(prompt_prefix):
            return prompt
        return f"{prompt_prefix}\n{prompt}"

    def translate_single_text(self, text: str, task_description: str, mod_name: str, source_lang: dict, target_lang: dict, mod_context: str, game_profile: dict) -> str:
        """【通用工作流】翻译单条文本，带一次调用，失败则返回原文。"""
        if not text:
            return ""

        prompt = self._build_single_text_prompt(text, task_description, mod_name, source_lang, target_lang, mod_context, game_profile)

        try:
            raw_response = self._call_api(self.client, prompt)
            translated_text = decode_single_text_response(raw_response)
            return normalize_model_output(translated_text, target_lang["code"], preserve_newlines=game_profile.get("format_adapter_id") == "surviving_mars_csv")
        except Exception as e:
            self.logger.exception(f"Single text translation failed for '{text[:30]}...': {e}")
            return text # Fallback to original text

    def generate_with_messages(self, messages: list[dict], temperature: float = 0.7) -> str:
        """
        【通用逻辑】支持基于消息的对话生成。
        默认实现将消息拼接为单个 Prompt，调用 _call_api。
        子类（如 OpenAIHandler）可以覆盖此方法以使用原生 Chat 接口。
        """
        system_instruction = ""
        user_content = ""
        
        for msg in messages:
            role = msg.get('role', 'user')
            content = msg.get('content', '')
            if role == 'system':
                system_instruction = content
            elif role == 'user':
                user_content += content + "\n"
        
        full_prompt = user_content
        if system_instruction:
            full_prompt = f"{system_instruction}\n\n{user_content}"
            
        try:
            # 使用 _call_api，这意味着所有实现了 _call_api 的子类都自动支持此功能
            return self._call_api(self.client, full_prompt)
        except Exception as e:
            self.logger.exception(f"Generate with messages failed: {e}")
            raise
