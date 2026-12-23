"""Replaces names that identify people or machines with pseudonyms (FR-ADM-21).

The same value always gets the same pseudonym inside one assessment, for
example WIN11-T1 -> HOST-1. Only SAGE Core knows the mapping.
"""

import re
from collections import Counter
from collections.abc import Iterable

EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
IPV4 = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
PROFILE = re.compile(r"(?i)(?<=\\users\\)[^\\/:*?\"<>|\r\n]+")
PATTERNS = (("EMAIL", EMAIL), ("IP", IPV4), ("USER", PROFILE))
PSEUDONYM = re.compile(r"\b(?:HOST|IP|USER|DOMAIN|EMAIL)-\d+\b")


class Masker:
    def __init__(self, known: Iterable[tuple[str, str]] = ()) -> None:
        """known: (kind, value) pairs that are always masked, for example ("HOST", "WIN11-T1")."""
        self.mapping: dict[str, tuple[str, str]] = {}  # lower-case value -> (original, pseudonym)
        self._counts: Counter[str] = Counter()
        for kind, value in known:
            if value:
                self._pseudonym(kind, value)

    def _pseudonym(self, kind: str, value: str) -> str:
        key = value.lower()
        if key not in self.mapping:
            self._counts[kind] += 1
            self.mapping[key] = (value, f"{kind}-{self._counts[kind]}")
        return self.mapping[key][1]

    def mask(self, text: str) -> str:
        for kind, pattern in PATTERNS:
            text = pattern.sub(lambda match, kind=kind: self._pseudonym(kind, match.group()), text)
        # Longest first, so that "WIN11-T10" is not cut by "WIN11-T1".
        for key in sorted(self.mapping, key=len, reverse=True):
            original, pseudonym = self.mapping[key]
            text = re.sub(rf"(?i)(?<!\w){re.escape(original)}(?!\w)", lambda _, p=pseudonym: p, text)
        return text


def unmask(text: str, mapping: dict[str, str]) -> str:
    """mapping: pseudonym -> original value (FR-ANL-42)."""
    return PSEUDONYM.sub(lambda match: mapping.get(match.group(), match.group()), text)
