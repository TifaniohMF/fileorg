"""Renommage en lot : regex, slug, préfixe/suffixe, numérotation par modèle."""

from __future__ import annotations

import fnmatch
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Optional, Set, Tuple

from .engine import Move
from .fsutil import unique_path


class RenameError(ValueError):
    """Option de renommage invalide."""


@dataclass
class RenameOptions:
    regex: Optional[Tuple[str, str]] = None  # (motif, remplacement) appliqué au nom sans extension
    slugify: bool = False
    lower: bool = False
    prefix: str = ""
    suffix: str = ""
    template: Optional[str] = None  # champs : {stem} {ext} {n} {date} {parent}
    start: int = 1

    def has_transformation(self) -> bool:
        return bool(
            self.regex or self.slugify or self.lower or self.prefix or self.suffix or self.template
        )


def slugify(text: str) -> str:
    """« Relevé Été 2024 (final).pdf » -> « releve-ete-2024-final »."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^A-Za-z0-9]+", "-", ascii_text).strip("-").lower()
    return slug or "fichier"


def new_name(path: Path, index: int, options: RenameOptions, pattern: Optional["re.Pattern"] = None) -> str:
    """Calcule le nouveau nom (avec extension) d'un fichier."""
    stem, ext = path.stem, path.suffix

    if pattern is not None:
        try:
            stem = pattern.sub(options.regex[1], stem)
        except (re.error, IndexError) as exc:
            raise RenameError(f"remplacement regex invalide : {exc}") from exc
    if options.slugify:
        stem, ext = slugify(stem), ext.lower()
    if options.lower:
        stem, ext = stem.lower(), ext.lower()
    stem = f"{options.prefix}{stem}{options.suffix}"

    if options.template:
        fields = {
            "stem": stem,
            "ext": ext,
            "n": index,
            "date": datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d"),
            "parent": path.parent.name,
        }
        try:
            name = options.template.format(**fields)
        except (KeyError, IndexError, ValueError) as exc:
            raise RenameError(
                f"modèle invalide ({exc!r}) ; champs disponibles : {{stem}} {{ext}} {{n}} {{date}} {{parent}}"
            ) from exc
    else:
        name = stem + ext

    if not name or name in {".", ".."} or "/" in name or "\\" in name:
        raise RenameError(f"nom généré invalide : {name!r}")
    return name


def plan_rename(
    files: Iterable[Path],
    options: RenameOptions,
    glob: Optional[str] = None,
) -> List[Move]:
    """Prépare les renommages, sans toucher au disque. Ne remplace jamais un fichier existant."""
    if not options.has_transformation():
        raise RenameError("aucune transformation demandée (voir fileorg rename --help)")

    pattern = None
    if options.regex:
        try:
            pattern = re.compile(options.regex[0])
        except re.error as exc:
            raise RenameError(f"expression régulière invalide : {exc}") from exc

    selected = [f for f in files if glob is None or fnmatch.fnmatch(f.name, glob)]
    taken: Set[Path] = set()
    moves: List[Move] = []

    for offset, path in enumerate(selected):
        name = new_name(path, options.start + offset, options, pattern)
        if name == path.name:
            continue
        destination = unique_path(path.with_name(name), taken)
        taken.add(destination)
        moves.append(Move(path, destination))
    return moves
