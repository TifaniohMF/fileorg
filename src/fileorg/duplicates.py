"""Détection de doublons : taille, puis empreinte partielle, puis SHA-256 complet."""

from __future__ import annotations

import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

CHUNK = 1024 * 1024
QUICK_BYTES = 64 * 1024
KEEP_STRATEGIES = ("oldest", "newest", "shortest")


@dataclass
class DuplicateGroup:
    """Un ensemble de fichiers strictement identiques (même contenu)."""

    digest: str
    size: int
    files: List[Path] = field(default_factory=list)

    @property
    def wasted(self) -> int:
        """Espace récupérable en supprimant tous les exemplaires sauf un."""
        return self.size * (len(self.files) - 1)

    def split(self, keep: str = "oldest") -> Tuple[Path, List[Path]]:
        """Sépare l'exemplaire à garder des doublons selon la stratégie choisie."""
        if keep not in KEEP_STRATEGIES:
            raise ValueError(f"stratégie inconnue : {keep!r}")

        def sort_key(path: Path):
            mtime = path.stat().st_mtime
            if keep == "newest":
                return (-mtime, len(str(path)), str(path))
            if keep == "shortest":
                return (len(path.name), mtime, str(path))
            return (mtime, len(str(path)), str(path))

        ordered = sorted(self.files, key=sort_key)
        return ordered[0], ordered[1:]


def _hash_file(path: Path, limit: Optional[int] = None) -> Optional[str]:
    """SHA-256 d'un fichier (ou de ses `limit` premiers octets). None si illisible."""
    digest = hashlib.sha256()
    remaining = limit
    try:
        with open(path, "rb") as handle:
            while remaining is None or remaining > 0:
                size = CHUNK if remaining is None else min(CHUNK, remaining)
                block = handle.read(size)
                if not block:
                    break
                digest.update(block)
                if remaining is not None:
                    remaining -= len(block)
    except OSError:
        return None
    return digest.hexdigest()


def find_duplicates(files: Iterable[Path], min_size: int = 1) -> List[DuplicateGroup]:
    """Regroupe les fichiers identiques, du plus gros gaspillage au plus petit."""
    by_size: Dict[int, List[Path]] = defaultdict(list)
    seen_inodes: Set[Tuple[int, int]] = set()

    for path in files:
        try:
            info = path.stat()
        except OSError:
            continue
        if info.st_size < min_size:
            continue
        if info.st_ino:  # les liens physiques pointent vers les mêmes données
            key = (info.st_dev, info.st_ino)
            if key in seen_inodes:
                continue
            seen_inodes.add(key)
        by_size[info.st_size].append(path)

    groups: List[DuplicateGroup] = []
    for size, same_size in by_size.items():
        if len(same_size) < 2:
            continue

        by_quick: Dict[str, List[Path]] = defaultdict(list)
        for path in same_size:
            quick = _hash_file(path, QUICK_BYTES)
            if quick is not None:
                by_quick[quick].append(path)

        for candidates in by_quick.values():
            if len(candidates) < 2:
                continue
            by_full: Dict[str, List[Path]] = defaultdict(list)
            for path in candidates:
                full = _hash_file(path)
                if full is not None:
                    by_full[full].append(path)
            for digest, identical in by_full.items():
                if len(identical) > 1:
                    groups.append(DuplicateGroup(digest, size, sorted(identical)))

    groups.sort(key=lambda g: (-g.wasted, str(g.files[0])))
    return groups
