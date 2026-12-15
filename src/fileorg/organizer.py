"""Tri automatique d'un dossier : par type, par date ou par extension."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set

from .categories import OTHER, build_lookup
from .engine import Move
from .fsutil import DUPES_DIR, iter_files, unique_path

MODES = ("type", "date", "ext")


def _target_folder(root: Path, path: Path, by: str, lookup: Dict[str, str]) -> Path:
    if by == "type":
        return root / lookup.get(path.suffix.lower(), OTHER)
    if by == "ext":
        ext = path.suffix.lstrip(".").upper()
        return root / (ext if ext else "SANS-EXTENSION")
    if by == "date":
        moment = datetime.fromtimestamp(path.stat().st_mtime)
        return root / f"{moment:%Y}" / f"{moment:%Y-%m}"
    raise ValueError(f"mode de tri inconnu : {by!r} (attendu : {', '.join(MODES)})")


def plan_organize(
    root,
    by: str = "type",
    recursive: bool = False,
    include_hidden: bool = False,
    categories: Optional[Dict[str, Set[str]]] = None,
) -> List[Move]:
    """Prépare la liste des déplacements, sans toucher au disque."""
    root = Path(root)
    lookup = build_lookup(categories)
    taken: Set[Path] = set()
    moves: List[Move] = []

    for path in iter_files(root, recursive, include_hidden, exclude_dirs=(DUPES_DIR,)):
        folder = _target_folder(root, path, by, lookup)
        if path.parent == folder:
            continue  # déjà au bon endroit
        destination = unique_path(folder / path.name, taken)
        taken.add(destination)
        moves.append(Move(path, destination))
    return moves
