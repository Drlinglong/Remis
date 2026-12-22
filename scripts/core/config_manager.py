import os
import json
import logging
from typing import Dict, Any, Set
from scripts.config import prompts

logger = logging.getLogger(__name__)

_MODEL_MIGRATION_KEY = "cloud_model_catalog_2026_12_21_migrated"
_CATALOG_MODEL_REPLACEMENTS = {
    "gemini": {"gemini-3.7-flash": "gemini-3.8-flash"},
    "openrouter": {"qwen/qwen3.8-max": "qwen/qwen3.8-max-0902"},
    "nvidia": {"deepseek-ai/deepseek-v4.1-flash": None},
}
_SAVED_MODEL_REPLACEMENTS = {
    "kimi": {"kimi-k2.7-code": "kimi-k3.1-pro"},
    "openrouter": {"google/gemini-3.7-flash": "google/gemini-3.8-flash"},
}

class ConfigManager:
    """
    Manages loading and providing access to externalized configurations.
    """
    
    def __init__(self, config_dir: str, user_data_dir: str = None):
        """
        :param config_dir: Path to read-only app configurations (game_profiles.json, etc.)
        :param user_data_dir: Path to writable user data. Defaults to config_dir if not specified.
        """
        self.config_dir = config_dir
        self.user_data_dir = user_data_dir or config_dir
        self._game_profiles = None
        self._api_providers = None

    @property
    def game_profiles(self) -> Dict[str, Any]:
        """Lazy load game profiles."""
        if self._game_profiles is None:
            self.load_game_profiles()
        return self._game_profiles

    def load_game_profiles(self) -> None:
        """Loads game profiles from JSON and hydrates them with Python objects."""
        path = os.path.join(self.config_dir, "game_profiles.json")
        try:
            if not os.path.exists(path):
                logger.warning(f"Game profiles config not found at {path}")
                self._game_profiles = {}
                return

            with open(path, 'r', encoding='utf-8') as f:
                raw_profiles = json.load(f)

            hydrated_profiles = {}
            for key, profile in raw_profiles.items():
                hydrated = profile.copy()
                
                # Hydrate Sets
                if "protected_items" in hydrated:
                    hydrated["protected_items"] = set(hydrated["protected_items"])
                
                # Hydrate Prompts
                preset = hydrated.get("prompt_preset")
                if preset:
                    hydrated["prompt_template"] = getattr(prompts, f"{preset}_PROMPT_TEMPLATE", prompts.VICTORIA3_PROMPT_TEMPLATE)
                    hydrated["single_prompt_template"] = getattr(prompts, f"{preset}_SINGLE_PROMPT_TEMPLATE", prompts.VICTORIA3_SINGLE_PROMPT_TEMPLATE)
                    hydrated["format_prompt"] = getattr(prompts, f"{preset}_FORMAT_PROMPT", prompts.VICTORIA3_FORMAT_PROMPT)
                
                # Handle Metadata File Path (if nested)
                if "metadata_file" in hydrated:
                    hydrated["metadata_file"] = os.path.normpath(hydrated["metadata_file"])

                # Use the 'id' field as the key for easier lookup in backend
                profile_id = key
                hydrated_profiles[profile_id] = hydrated

            self._game_profiles = hydrated_profiles
            logger.info(f"Loaded {len(hydrated_profiles)} game profiles from {path}")

        except Exception as e:
            logger.error(f"Failed to load game profiles: {e}")
            raise

    @property
    def api_providers(self) -> Dict[str, Any]:
        """Lazy load api providers."""
        if self._api_providers is None:
            self.load_api_providers()
        return self._api_providers

    def load_api_providers(self) -> None:
        """Loads API providers from JSON."""
        path = os.path.join(self.config_dir, "api_providers.json")
        try:
            if not os.path.exists(path):
                logger.warning(f"API providers config not found at {path}")
                self._api_providers = {}
                return

            with open(path, 'r', encoding='utf-8') as f:
                self._api_providers = json.load(f)
            logger.info(f"Loaded {len(self._api_providers)} API providers from {path}")

        except Exception as e:
            logger.error(f"Failed to load API providers: {e}")
    @property
    def user_config_path(self) -> str:
        return os.path.join(self.user_data_dir, "config.json")

    def _load_user_config(self) -> Dict[str, Any]:
        """Loads the generic user configuration."""
        try:
            if not os.path.exists(self.user_config_path):
                return {_MODEL_MIGRATION_KEY: True}
            with open(self.user_config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            self._migrate_saved_cloud_models(config)
            return config
        except Exception as e:
            logger.error(f"Failed to load user config: {e}")
            return {}

    def _migrate_saved_cloud_models(self, config: Dict[str, Any]) -> None:
        """Resolve old selections in memory and persist them on the next settings write."""
        if config.get(_MODEL_MIGRATION_KEY):
            return
        overrides = config.get("provider_config")
        overrides = overrides if isinstance(overrides, dict) else {}
        copilot = config.get("copilot_settings")
        for provider_id in _CATALOG_MODEL_REPLACEMENTS.keys() | _SAVED_MODEL_REPLACEMENTS.keys():
            provider = self.api_providers.get(provider_id)
            if not provider:
                continue
            override = overrides.get(provider_id)
            override = override if isinstance(override, dict) else {}
            base_url = str(provider.get("base_url") or "").rstrip("/")
            if str(override.get("api_url") or base_url).rstrip("/") != base_url:
                continue

            catalog_replacements = _CATALOG_MODEL_REPLACEMENTS.get(provider_id, {})
            selected_replacements = catalog_replacements | _SAVED_MODEL_REPLACEMENTS.get(provider_id, {})
            selected = override.get("selected_model")
            if isinstance(selected, str) and selected in selected_replacements:
                override["selected_model"] = selected_replacements[selected] or provider["default_model"]
            models = override.get("models")
            if catalog_replacements and isinstance(models, list) and all(isinstance(model, str) for model in models):
                models = (catalog_replacements.get(model, model) for model in models)
                override["models"] = list(dict.fromkeys(model for model in models if model is not None))
            if isinstance(copilot, dict) and copilot.get("provider") == provider_id:
                model = copilot.get("model")
                if isinstance(model, str) and model in selected_replacements:
                    copilot["model"] = selected_replacements[model] or provider["default_model"]
        config[_MODEL_MIGRATION_KEY] = True

    def _save_user_config(self, config: Dict[str, Any]) -> None:
        """Saves the generic user configuration."""
        try:
            # Ensure the directory exists before saving
            os.makedirs(self.user_data_dir, exist_ok=True)
            with open(self.user_config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=4, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save user config: {e}")

    def get_value(self, key: str, default: Any = None) -> Any:
        """Retrieves a value from the user configuration."""
        config = self._load_user_config()
        return config.get(key, default)

    def get_values(self, defaults: Dict[str, Any]) -> Dict[str, Any]:
        """Retrieve selected settings from one read of the user configuration."""
        config = self._load_user_config()
        return {key: config.get(key, default) for key, default in defaults.items()}

    def set_value(self, key: str, value: Any) -> None:
        """Sets a value in the user configuration and persists it."""
        config = self._load_user_config()
        config[key] = value
        self._save_user_config(config)

    def update_nested_value(self, parent_key: str, child_key: str, value: Any) -> None:
        """Updates or adds a value within a nested dictionary in the user configuration."""
        config = self._load_user_config()
        if parent_key not in config or not isinstance(config[parent_key], dict):
            config[parent_key] = {}
        config[parent_key][child_key] = value
        self._save_user_config(config)

# Singleton instance
# Assuming DATA_DIR/config is the location
# We need to import paths from app_settings, but app_settings imports US?
# Circular dependency risk if we put the singleton instantiation here AND import it in app_settings.
# Ideally, app_settings defines paths, and we import paths here.
# But app_settings wants to use ConfigManager to EXPOSE game_profiles.

# Solution:
# 1. ConfigManager doesn't import app_settings. It takes paths in __init__.
# 2. app_settings imports ConfigManager class.
# 3. app_settings instantiates ConfigManager(DATA_DIR/config).
# 4. app_settings.GAME_PROFILES = config_manager.game_profiles
