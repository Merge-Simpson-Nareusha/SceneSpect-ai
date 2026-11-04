from __future__ import annotations

import json
import shutil
from pathlib import Path


class ArtifactStore:
    def __init__(self, root: Path):
        self.root = Path(root)

    def _destination(self, relative_path: str | Path) -> Path:
        relative = Path(relative_path)
        # CONSTRAINT: 실행 산출물은 run root 밖에 쓰지 못한다(절대경로·.. 거부).
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Artifact paths must stay inside the run root")

        root = self.root.resolve()
        destination = (root / relative).resolve()
        if destination != root and root not in destination.parents:
            raise ValueError("Artifact paths must stay inside the run root")
        return destination

    def save_input(self, source: Path) -> Path:
        source = Path(source)
        if not source.is_file():
            raise FileNotFoundError(source)

        destination = self._destination(Path("input") / source.name)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        return destination

    def save_json(self, relative_path: str | Path, payload: object) -> Path:
        destination = self._destination(relative_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        return destination

    def save_bytes(self, relative_path: str | Path, payload: bytes) -> Path:
        destination = self._destination(relative_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        return destination
