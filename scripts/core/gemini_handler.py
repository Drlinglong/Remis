import os
import logging
from typing import Any
from google import genai
from google.genai import types

from scripts.core.base_handler import BaseApiHandler
from scripts.core.gemini_request_config import gemini_sdk_config
from scripts.core.translation_diagnostic_capture import provider_request
from scripts.core.translation_diagnostics import record
from scripts.core.translation_output_contract import (
    BATCH_ENVELOPE_SYSTEM_PROMPT, gemini_generation_config,
)

class GeminiHandler(BaseApiHandler):
    """Gemini API Handler子类"""

    def _generate_content(self, client: Any, **kwargs):
        if kwargs.get("config"):
            kwargs["config"] = types.GenerateContentConfig(**gemini_sdk_config(kwargs["config"]))
        try:
            return self._send_generate_content(client, kwargs, http_options={'timeout': 300})
        except TypeError as exc:
            if "http_options" not in str(exc):
                raise
            self.logger.warning(
                "Installed google-genai SDK does not support http_options on generate_content; retrying without it."
            )
            record("events", "provider_transport_option_retry", provider=self.provider_name)
            return self._send_generate_content(client, kwargs)

    def _send_generate_content(self, client, body, **options):
        with provider_request(self.provider_name, "generateContent", body) as received:
            response = client.models.generate_content(**body, **options)
            received(response)
            return response

    def initialize_client(self) -> Any:
        """【必须由子类实现】初始化并配置Gemini的API客户端。"""
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            self.logger.error("API Key 'GEMINI_API_KEY' not found in environment variables.")
            raise ValueError("GEMINI_API_KEY not set")
        try:
            # The genai.configure() method is deprecated.
            # The API key is now passed directly to the genai.Client constructor.
            client = genai.Client(api_key=api_key)
            self.logger.info("Gemini client initialized successfully.")
            return client
        except Exception as e:
            self.logger.exception(f"Error initializing Gemini client: {e}")
            raise

    def _call_api(self, client: Any, prompt: str) -> str:
        """【必须由子类实现】执行对Gemini API的调用并返回原始文本响应。"""
        provider_config = self.get_provider_config()
        model_name = provider_config.get("default_model", "gemini-3.8-flash")
        
        generation_config = self._reasoning_request_parameters()

        try:
            # Pass the generation_config to the API call
            response = self._generate_content(
                client,
                model=model_name,
                contents=prompt,
                config=generation_config or None,
            )
            self._record_model_response(response)
            return self._response_text(response)
        except Exception as e:
            self.logger.exception(f"Gemini API call failed: {e}")
            raise

    @staticmethod
    def _response_text(response: Any) -> str:
        # SAFE EXTRACTION: Avoid the 'thought_signature' warning by extracting only text parts
        # Response parts can contain Text, Thought, Call, etc.
        if response.candidates and response.candidates[0].content.parts:
            text_parts = [part.text for part in response.candidates[0].content.parts if part.text]
            if text_parts:
                return "".join(text_parts).strip()

        # Fallback to .text if parts extraction fails (will trigger warning but at least returns something)
        return (response.text or "").strip()

    def _call_schema_batch_api(self, client: Any, prompt: str, expected_count: int) -> str:
        """Request the batch envelope through Gemini's native JSON Schema output."""
        provider_config = self.get_provider_config()
        config = {
            **self._reasoning_request_parameters(),
            **gemini_generation_config(expected_count),
            "system_instruction": BATCH_ENVELOPE_SYSTEM_PROMPT,
        }
        response = self._generate_content(
            client,
            model=provider_config.get("default_model", "gemini-3.8-flash"),
            contents=prompt,
            config=config,
        )
        self._record_model_response(response)
        return self._response_text(response)

    def generate_with_messages(self, messages: list[dict], temperature: float = 0.7) -> str:
        """
        Supports chat-like interaction for NeologismMiner.
        """
        provider_config = self.get_provider_config()
        model_name = provider_config.get("default_model", "gemini-3.8-flash")
        
        # Convert messages to Gemini format if needed, or just concatenate for now
        # Gemini client supports chat history, but for single turn we can just use generate_content
        # with system instruction if supported, or just prompt engineering.
        
        # Extract system prompt
        system_instruction = None
        user_content = ""
        
        for msg in messages:
            if msg['role'] == 'system':
                system_instruction = msg['content']
            elif msg['role'] == 'user':
                user_content += msg['content'] + "\n"
        
        try:
            # New Gemini API supports system_instruction in generation_config or client.models.generate_content
            # Let's try passing it in config or as argument if supported by library version
            # Based on google-genai library, it might be 'config'
            
            # Simple fallback: Prepend system prompt
            full_prompt = user_content
            if system_instruction:
                full_prompt = f"{system_instruction}\n\n{user_content}"
            
            response = self._generate_content(
                self.client,
                model=model_name,
                contents=full_prompt,
                config={"temperature": temperature, **self._reasoning_request_parameters()},
            )
            self._record_model_response(response)
            return response.text.strip()
        except Exception as e:
            self.logger.exception(f"Gemini chat generation failed: {e}")
            return ""
