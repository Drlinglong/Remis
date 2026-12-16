# scripts/core/siliconflow_handler.py
import os
from openai import OpenAI
import logging

from scripts.app_settings import API_PROVIDERS
from scripts.core.base_handler import BaseApiHandler
from scripts.core.translation_diagnostic_capture import chat_completion

class SiliconFlowHandler(BaseApiHandler):
    """SiliconFlow API Handler子类"""

    def initialize_client(self):
        """【必须由子类实现】初始化并返回SiliconFlow的API客户端 (使用OpenAI兼容模式)。"""
        api_key = os.getenv("SILICONFLOW_API_KEY")
        if not api_key:
            self.logger.error("API Key 'SILICONFLOW_API_KEY' not found in environment variables.")
            raise ValueError("SILICONFLOW_API_KEY not set")

        try:
            provider_config = self.get_provider_config()
            base_url = provider_config.get("base_url")
            
            client = OpenAI(
                api_key=api_key,
                base_url=base_url
            )
            
            model_name = provider_config.get("default_model")
            self.logger.info(f"SiliconFlow client initialized successfully, using model: {model_name}")
            self.logger.info(f"Using base URL: {base_url}")
            return client
        except Exception as e:
            self.logger.exception(f"Error initializing SiliconFlow client: {e}")
            raise

    def _call_api(self, client: OpenAI, prompt: str) -> str:
        """【必须由子类实现】执行对SiliconFlow API的调用并返回原始文本响应。"""
        provider_config = self.get_provider_config()
        model_name = provider_config.get("default_model")

        try:
            request_kwargs = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": "You are a professional translator for game mods."},
                    {"role": "user", "content": prompt}
                ],
            }
            response = chat_completion(
                client, self.provider_name,
                **self._apply_reasoning_to_openai_kwargs(request_kwargs)
            )
            self._record_model_response(response)
            return response.choices[0].message.content.strip()
        except Exception as e:
            self.logger.exception(f"SiliconFlow API call failed: {e}")
            raise
