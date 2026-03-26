"""
Palia-Link AI — Configuration Manager
Loads, saves, and provides defaults for config.json.
"""

import json
import os
from pathlib import Path
from typing import Any, Optional

DEFAULT_CONFIG = {
    "model": "gemma2:9b",
    "ollama_url": "http://localhost:11434",
    "roi": None,
    "ui": {
        "opacity": 0.85,
        "font_size": 13,
        "width": 380,
        "theme": "dark",
    },
    "capture_fps": 3,
    "context_window": 5,
    "diff_threshold": 0.95,
    "ocr_confidence_min": 0.6,
    "log_level": "INFO",
}

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = _PROJECT_ROOT / "config.json"


class ConfigManager:
    """Thread-safe singleton configuration manager."""

    _instance: Optional["ConfigManager"] = None

    def __new__(cls) -> "ConfigManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._data = {}
            cls._instance._loaded = False
        return cls._instance

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load(self, path: Optional[str] = None) -> dict:
        """Load config from disk, merging with defaults."""
        config_path = Path(path) if path else CONFIG_PATH
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
            self._data = self._deep_merge(DEFAULT_CONFIG, user_cfg)
        else:
            self._data = dict(DEFAULT_CONFIG)
        self._loaded = True
        return self._data

    def save(self, path: Optional[str] = None) -> None:
        """Persist current config to disk."""
        config_path = Path(path) if path else CONFIG_PATH
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    def get(self, key: str, default: Any = None) -> Any:
        """Dot-notation getter: 'ui.opacity' → self._data['ui']['opacity']."""
        if not self._loaded:
            self.load()
        keys = key.split(".")
        val = self._data
        for k in keys:
            if isinstance(val, dict):
                val = val.get(k)
            else:
                return default
            if val is None:
                return default
        return val

    def set(self, key: str, value: Any) -> None:
        """Dot-notation setter with auto-save."""
        if not self._loaded:
            self.load()
        keys = key.split(".")
        d = self._data
        for k in keys[:-1]:
            d = d.setdefault(k, {})
        d[keys[-1]] = value
        self.save()

    @property
    def data(self) -> dict:
        if not self._loaded:
            self.load()
        return self._data

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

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
