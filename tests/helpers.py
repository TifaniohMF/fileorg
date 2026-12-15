"""Aides communes aux tests."""

import os
import tempfile
import unittest
from pathlib import Path
from typing import Dict, Optional, Union


class TempDirTestCase(unittest.TestCase):
    """Fournit un dossier temporaire `self.root`, supprimé après chaque test."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name).resolve()

    def make(self, mapping: Dict[str, Union[str, bytes]], mtime: Optional[float] = None) -> None:
        """Crée des fichiers : {"sous/dossier/a.txt": "contenu"}."""
        for relative, content in mapping.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, str):
                path.write_text(content, encoding="utf-8")
            else:
                path.write_bytes(content)
            if mtime is not None:
                os.utime(path, (mtime, mtime))

    def tree(self) -> set:
        """Ensemble des fichiers présents (chemins relatifs, hors journal)."""
        return {
            p.relative_to(self.root).as_posix()
            for p in self.root.rglob("*")
            if p.is_file() and p.name != ".fileorg_journal.json"
        }
