"""The credentials that the agent receives when it enrolls, kept in a local file."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Identity:
    core_url: str
    agent_id: str
    secret: str
    simulated: bool = False

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # 0o600: only the owner can read it. On Windows, protect the folder with NTFS permissions.
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as file:
            json.dump(asdict(self), file)

    @staticmethod
    def load(path: Path) -> "Identity":
        return Identity(**json.loads(path.read_text(encoding="utf-8")))
