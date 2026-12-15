"""Journal des opérations : permet d'annuler la dernière action avec `fileorg undo`."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Tuple

from .fsutil import JOURNAL_NAME, relposix


class Journal:
    """Journal JSON stocké à la racine du dossier traité."""

    MAX_BATCHES = 50

    def __init__(self, root) -> None:
        self.root = Path(root)
        self.path = self.root / JOURNAL_NAME

    def load(self) -> List[dict]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, list):
                raise ValueError("format de journal invalide")
            return data
        except (ValueError, OSError):
            # Journal illisible : on le met de côté au lieu de planter.
            try:
                os.replace(self.path, self.path.with_suffix(".corrupt"))
            except OSError:
                pass
            return []

    def save(self, batches: List[dict]) -> None:
        if not batches:
            try:
                self.path.unlink()
            except FileNotFoundError:
                pass
            return
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(batches, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def add_batch(self, command: str, pairs: Iterable[Tuple[Path, Path]]) -> dict:
        """Enregistre une opération (liste de couples source -> destination)."""
        batches = self.load()
        batch = {
            "id": (batches[-1]["id"] + 1) if batches else 1,
            "time": datetime.now().isoformat(timespec="seconds"),
            "command": command,
            "moves": [
                {"from": relposix(src, self.root), "to": relposix(dst, self.root)}
                for src, dst in pairs
            ],
        }
        batches.append(batch)
        self.save(batches[-self.MAX_BATCHES:])
        return batch
