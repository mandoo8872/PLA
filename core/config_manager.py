"""
Palia-Link AI — Configuration Manager
Loads, saves, and provides defaults for split profiles (General vs Game-specific).
"""

import json
import logging
import os
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("palia_link")

DEFAULT_GENERAL = {
    "active_profile": "Palia",
    "llm_backend": "ollama",
    "model": "gemma2:9b",
    "ollama_url": "http://localhost:11434",
    "ui": {
        "opacity": 0.85,
        "font_size": 13,
        "width": 380,
        "theme": "dark",
    },
    "log_level": "INFO",
}

DEFAULT_PROFILE = {
    "roi": None,
    "capture_fps": 3,
    "context_window": 5,
    "change_threshold": 0.01,
    "min_text_density": 0.005,
    "ocr_confidence_min": 0.6,
    "system_prompt": "",
}

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = _PROJECT_ROOT / "profiles"
LEGACY_CONFIG_PATH = _PROJECT_ROOT / "config.json"


class ConfigManager:
    """Thread-safe singleton configuration manager supporting active profiles."""

    _instance: Optional["ConfigManager"] = None
    _general_data: dict
    _profile_data: dict
    _loaded: bool

    def __new__(cls) -> "ConfigManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._general_data = {}
            cls._instance._profile_data = {}
            cls._instance._loaded = False
        return cls._instance

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load(self) -> dict:
        """Load configuration from the profiles directory."""
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)
        general_path = PROFILES_DIR / "General.json"

        # 1. Migration from legacy config.json
        if LEGACY_CONFIG_PATH.exists() and not general_path.exists():
            self._migrate_legacy_config()

        # 2. Load General Settings
        if general_path.exists():
            with open(general_path, "r", encoding="utf-8") as f:
                user_gen = json.load(f)
            self._general_data = self._deep_merge(DEFAULT_GENERAL, user_gen)
        else:
            self._general_data = dict(DEFAULT_GENERAL)
            # Automatically save the default general structure
            with open(general_path, "w", encoding="utf-8") as f:
                json.dump(self._general_data, f, indent=2, ensure_ascii=False)

        # 3. Load Active Profile (Game Specific)
        active_prof = self._general_data.get("active_profile", "Palia")
        profile_path = PROFILES_DIR / f"{active_prof}.json"

        if profile_path.exists():
            with open(profile_path, "r", encoding="utf-8") as f:
                user_prof = json.load(f)
            self._profile_data = self._deep_merge(DEFAULT_PROFILE, user_prof)
        else:
            self._profile_data = dict(DEFAULT_PROFILE)
            with open(profile_path, "w", encoding="utf-8") as f:
                json.dump(self._profile_data, f, indent=2, ensure_ascii=False)

        self._loaded = True
        return self.data

    def save(self) -> None:
        """Persist current config to disk, routed to appropriate JSON files."""
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)
        
        general_path = PROFILES_DIR / "General.json"
        with open(general_path, "w", encoding="utf-8") as f:
            json.dump(self._general_data, f, indent=2, ensure_ascii=False)

        active_prof = self._general_data.get("active_profile", "Palia")
        profile_path = PROFILES_DIR / f"{active_prof}.json"
        with open(profile_path, "w", encoding="utf-8") as f:
            json.dump(self._profile_data, f, indent=2, ensure_ascii=False)

    def get(self, key: str, default: Any = None) -> Any:
        """
        Dot-notation getter: 'ui.opacity' → self._general_data['ui']['opacity'].
        Looks in 'profile' first, then 'general'.
        """
        if not self._loaded:
            self.load()
            
        keys = key.split(".")
        
        # Try finding in profile_data first (overrides)
        val = self._profile_data
        for k in keys:
            if isinstance(val, dict):
                val = val.get(k)
            else:
                val = None
                break
        if val is not None:
            return val
            
        # Try finding in general_data
        val = self._general_data
        for k in keys:
            if isinstance(val, dict):
                val = val.get(k)
            else:
                return default
            if val is None:
                return default
        return val

    def set(self, key: str, value: Any) -> None:
        """Dot-notation setter routed to the correct module + auto-save."""
        if not self._loaded:
            self.load()
            
        keys = key.split(".")
        top_level_key = keys[0]
        
        # Route logic: if it exists in DEFAULT_GENERAL, save to general, else profile
        if top_level_key in DEFAULT_GENERAL:
            d = self._general_data
        else:
            d = self._profile_data
            
        for k in keys[:-1]:
            d = d.setdefault(k, {})
        d[keys[-1]] = value
        
        self.save()

    @property
    def data(self) -> dict:
        """Return a single flattened dict containing merged structure."""
        if not self._loaded:
            self.load()
        # Merge general and profile for read-only viewing
        return {**self._general_data, **self._profile_data}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _migrate_legacy_config(self):
        """Migrate existing config.json to profiles/ structure."""
        logger.info("Migrating legacy config.json -> profiles/")
        try:
            with open(LEGACY_CONFIG_PATH, "r", encoding="utf-8") as f:
                old_data = json.load(f)
            
            gen_data = dict(DEFAULT_GENERAL)
            prof_data = dict(DEFAULT_PROFILE)
            
            for k, v in old_data.items():
                if k in gen_data:
                    gen_data[k] = v
                else:
                    prof_data[k] = v
                    
            with open(PROFILES_DIR / "General.json", "w", encoding="utf-8") as f:
                json.dump(gen_data, f, indent=2, ensure_ascii=False)
                
            with open(PROFILES_DIR / "Palia.json", "w", encoding="utf-8") as f:
                json.dump(prof_data, f, indent=2, ensure_ascii=False)
                
            # Rename legacy config instead of deleting for safety
            os.rename(LEGACY_CONFIG_PATH, LEGACY_CONFIG_PATH.with_suffix(".json.bak"))
        except Exception as e:
            logger.error(f"Migration failed: {e}")

    @staticmethod
    def _deep_merge(base: dict, override: dict) -> dict:
        """Recursively merge override into base."""
        result = dict(base)
        for k, v in override.items():
            if k in result and isinstance(result[k], dict) and isinstance(v, dict):
                result[k] = ConfigManager._deep_merge(result[k], v)
            else:
                result[k] = v
        return result
