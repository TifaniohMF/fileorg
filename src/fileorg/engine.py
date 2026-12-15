"""Exécution des déplacements et annulation, avec journalisation."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from .fsutil import remove_empty_parents, safe_move, unique_path
from .history import Journal


@dataclass(frozen=True)
class Move:
    """Un déplacement (ou renommage) prévu : src -> dst."""

    src: Path
    dst: Path


def apply_moves(
    root, moves: Iterable[Move], command: str, record: bool = True
) -> Tuple[List[Move], List[Tuple[Move, str]]]:
    """Exécute les déplacements un par un et les enregistre dans le journal.

    Un échec sur un fichier n'arrête pas les autres. Les déplacements réussis
    sont toujours journalisés, même si une erreur survient en cours de route.
    """
    done: List[Move] = []
    errors: List[Tuple[Move, str]] = []
    try:
        for move in moves:
            try:
                safe_move(move.src, move.dst)
                done.append(move)
            except OSError as exc:
                errors.append((move, str(exc)))
    finally:
        if record and done:
            Journal(root).add_batch(command, [(m.src, m.dst) for m in done])
    return done, errors


def undo_last(root) -> Tuple[Optional[dict], int, List[str]]:
    """Annule la dernière opération journalisée.

    Retourne (lot annulé ou None, nombre de fichiers restaurés, avertissements).
    """
    root = Path(root)
    journal = Journal(root)
    batches = journal.load()
    if not batches:
        return None, 0, []

    batch = batches[-1]
    restored = 0
    warnings: List[str] = []

    for move in reversed(batch["moves"]):
        current = root / move["to"]
        original = root / move["from"]

        if not os.path.lexists(current):
            warnings.append(f"introuvable, ignoré : {move['to']}")
            continue

        target = unique_path(original)
        if target != original:
            warnings.append(
                f"{move['from']} existe déjà : restauré sous {target.relative_to(root).as_posix()}"
            )
        try:
            safe_move(current, target)
            restored += 1
            remove_empty_parents(current.parent, root)
        except OSError as exc:
            warnings.append(f"échec pour {move['to']} : {exc}")

    journal.save(batches[:-1])
    return batch, restored, warnings
