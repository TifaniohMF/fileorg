"""Utilitaires bas niveau : parcours de dossiers, noms uniques, déplacements sûrs."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Iterable, Iterator, Optional, Set

JOURNAL_NAME = ".fileorg_journal.json"
DUPES_DIR = "_Doublons"


def _is_skipped(name: str, include_hidden: bool) -> bool:
    if name == JOURNAL_NAME:
        return True
    return not include_hidden and name.startswith(".")


def iter_files(
    root,
    recursive: bool = False,
    include_hidden: bool = False,
    exclude_dirs: Iterable[str] = (),
) -> Iterator[Path]:
    """Parcourt un dossier et produit les fichiers (jamais les liens symboliques)."""
    root = Path(root)
    excluded = set(exclude_dirs)

    if not recursive:
        for entry in sorted(root.iterdir()):
            if _is_skipped(entry.name, include_hidden):
                continue
            if entry.is_file() and not entry.is_symlink():
                yield entry
        return

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in excluded and (include_hidden or not d.startswith("."))
        )
        for name in sorted(filenames):
            if _is_skipped(name, include_hidden):
                continue
            path = Path(dirpath) / name
            if not path.is_symlink():
                yield path


def unique_path(path: Path, taken: Optional[Set[Path]] = None) -> Path:
    """Retourne un chemin libre : ajoute « (1) », « (2) »... si le nom existe déjà.

    `taken` contient les destinations déjà prévues dans le plan en cours.
    """
    taken = taken if taken is not None else set()
    candidate = path
    n = 1
    while os.path.lexists(candidate) or candidate in taken:
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate


def safe_move(src: Path, dst: Path) -> None:
    """Déplace un fichier sans jamais écraser la destination."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(dst):
        raise FileExistsError(f"la destination existe déjà : {dst}")
    shutil.move(str(src), str(dst))


def remove_empty_parents(start: Path, stop: Path) -> None:
    """Supprime les dossiers vides en remontant de `start` jusqu'à `stop` (exclu)."""
    stop = Path(stop).resolve()
    current = Path(start)
    while True:
        try:
            resolved = current.resolve()
            if resolved == stop or stop not in resolved.parents:
                break
            current.rmdir()
        except OSError:
            break
        current = current.parent


def relposix(path: Path, root: Path) -> str:
    """Chemin relatif à `root`, avec des « / » quel que soit le système."""
    return Path(os.path.relpath(path, root)).as_posix()


def human_size(size: float) -> str:
    """Formate une taille en octets de façon lisible (Ko, Mo, Go...)."""
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if size < 1024 or unit == "To":
            return f"{size:.0f} {unit}" if unit == "o" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} To"
