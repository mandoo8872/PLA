"""
Palia-Link AI — Glossary Engine
Loads the Palia term dictionary and applies pre/post translation substitutions.
"""

import json
import re
from pathlib import Path
from typing import Dict, Optional


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
GLOSSARY_PATH = _PROJECT_ROOT / "glossary.json"


class Glossary:
    """Manages Palia-specific term mappings for accurate translation."""

    def __init__(self, path: Optional[str] = None):
        self._terms: Dict[str, str] = {}
        self._reverse: Dict[str, str] = {}
        self._pattern: Optional[re.Pattern] = None
        self._reverse_pattern: Optional[re.Pattern] = None
        self.load(path)

    def load(self, path: Optional[str] = None) -> None:
        """Load glossary from JSON file."""
        glossary_path = Path(path) if path else GLOSSARY_PATH
        if not glossary_path.exists():
            return

        with open(glossary_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self._terms = data.get("terms", {})
        self._reverse = {v: k for k, v in self._terms.items()}
        self._build_patterns()

    def _build_patterns(self) -> None:
        """Build regex patterns for fast substitution (longest match first)."""
        if self._terms:
            # Sort by length descending so "Proudhorn Sernuk" matches before "Sernuk"
            sorted_en = sorted(self._terms.keys(), key=len, reverse=True)
            escaped = [re.escape(t) for t in sorted_en]
            self._pattern = re.compile(
                r"\b(" + "|".join(escaped) + r")\b",
                re.IGNORECASE,
            )

        if self._reverse:
            sorted_kr = sorted(self._reverse.keys(), key=len, reverse=True)
            escaped_kr = [re.escape(t) for t in sorted_kr]
            self._reverse_pattern = re.compile(
                "(" + "|".join(escaped_kr) + ")",
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def inject_en_to_kr(self, text: str) -> str:
        """
        Replace known English terms with Korean equivalents in the text.
        Used BEFORE sending to the LLM for inbound translation.
        """
        if not self._pattern:
            return text

        def _replace(m: re.Match) -> str:
            original = m.group(0)
            # Case-insensitive lookup
            for key, val in self._terms.items():
                if key.lower() == original.lower():
                    return val
            return original

        return self._pattern.sub(_replace, text)

    def inject_kr_to_en(self, text: str) -> str:
        """
        Replace known Korean terms with English equivalents.
        Used BEFORE sending to the LLM for outbound translation.
        """
        if not self._reverse_pattern:
            return text
        return self._reverse_pattern.sub(
            lambda m: self._reverse.get(m.group(0), m.group(0)),
            text,
        )

    def build_context_hint(self, text: str) -> str:
        """
        Build a glossary context string for the LLM prompt.
        Only includes terms that appear in the input text.
        """
        if not self._pattern:
            return ""

        found = self._pattern.findall(text)
        if not found:
            return ""

        hints = []
        seen = set()
        for term in found:
            key = term.lower()
            if key in seen:
                continue
            seen.add(key)
            for k, v in self._terms.items():
                if k.lower() == key:
                    hints.append(f"{k} = {v}")
                    break

        return "【용어 참고】 " + ", ".join(hints)

    @property
    def term_count(self) -> int:
        return len(self._terms)
