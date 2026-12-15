"""Interface en ligne de commande de fileorg."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Set

from . import __version__
from .categories import load_categories
from .duplicates import KEEP_STRATEGIES, find_duplicates
from .engine import Move, apply_moves, undo_last
from .fsutil import DUPES_DIR, human_size, iter_files, relposix, unique_path
from .history import Journal
from .organizer import MODES, plan_organize
from .renamer import RenameError, RenameOptions, plan_rename


def _err(message: str) -> None:
    print(f"Erreur : {message}", file=sys.stderr)


def _resolve_dir(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_dir():
        raise NotADirectoryError(f"« {value} » n'est pas un dossier existant")
    return path.resolve()


def _print_moves(root: Path, moves: Sequence[Move]) -> None:
    for move in moves:
        print(f"  {relposix(move.src, root)}  ->  {relposix(move.dst, root)}")


def _confirm(question: str) -> bool:
    """Demande confirmation. Hors terminal interactif, refuse sans jamais bloquer."""
    if not sys.stdin.isatty():
        return False
    try:
        return input(f"{question} [o/N] ").strip().lower() in {"o", "oui", "y", "yes"}
    except EOFError:
        return False


def _run_moves(root: Path, moves: List[Move], command: str, apply: bool, verb: str, directory: str) -> int:
    """Affiche le plan ; l'exécute seulement avec --apply."""
    if not moves:
        print("Rien à faire : tout est déjà en ordre.")
        return 0

    _print_moves(root, moves)
    if not apply:
        print(
            f"\nAperçu : {len(moves)} fichier(s) seraient {verb}s. Rien n'a été modifié.\n"
            "Relancez la même commande avec --apply pour l'exécuter."
        )
        return 0

    done, errors = apply_moves(root, moves, command)
    print(f"\n{len(done)} fichier(s) {verb}(s). Pour annuler : fileorg undo {directory}")
    for move, message in errors:
        _err(f"{relposix(move.src, root)} : {message}")
    return 1 if errors else 0


def cmd_organize(args: argparse.Namespace) -> int:
    root = _resolve_dir(args.directory)
    categories = load_categories(args.config) if args.config else None
    moves = plan_organize(root, args.by, args.recursive, args.hidden, categories)
    return _run_moves(root, moves, f"organize --by {args.by}", args.apply, "déplacé", args.directory)


def cmd_rename(args: argparse.Namespace) -> int:
    root = _resolve_dir(args.directory)
    options = RenameOptions(
        regex=tuple(args.regex) if args.regex else None,
        slugify=args.slugify,
        lower=args.lower,
        prefix=args.prefix,
        suffix=args.suffix,
        template=args.template,
        start=args.start,
    )
    files = iter_files(root, args.recursive, args.hidden, exclude_dirs=(DUPES_DIR,))
    moves = plan_rename(files, options, args.pattern)
    return _run_moves(root, moves, "rename", args.apply, "renommé", args.directory)


def cmd_dupes(args: argparse.Namespace) -> int:
    root = _resolve_dir(args.directory)
    files = iter_files(root, not args.flat, args.hidden, exclude_dirs=(DUPES_DIR,))
    groups = find_duplicates(files, args.min_size)
    if not groups:
        print("Aucun doublon trouvé.")
        return 0

    extras_all: List[Path] = []
    wasted = 0
    for number, group in enumerate(groups, 1):
        keeper, extras = group.split(args.keep)
        extras_all.extend(extras)
        wasted += group.wasted
        print(
            f"Groupe {number} : {len(group.files)} fichiers de {human_size(group.size)} "
            f"(récupérable : {human_size(group.wasted)})"
        )
        print(f"  GARDER   {relposix(keeper, root)}")
        for extra in extras:
            print(f"  doublon  {relposix(extra, root)}")

    print(
        f"\n{len(groups)} groupe(s), {len(extras_all)} doublon(s), "
        f"{human_size(wasted)} récupérables."
    )

    if args.action == "report":
        print("Astuce : --action move range les doublons dans _Doublons/ (annulable).")
        return 0

    if args.action == "move":
        # On garde l'arborescence d'origine dans _Doublons/ ; les collisions de noms sont évitées.
        taken: Set[Path] = set()
        planned: List[Move] = []
        for extra in extras_all:
            dst = unique_path(root / DUPES_DIR / relposix(extra, root), taken)
            taken.add(dst)
            planned.append(Move(extra, dst))
        if not args.apply:
            print(f"\nAperçu : {len(planned)} doublon(s) seraient déplacés dans {DUPES_DIR}/. "
                  "Rien n'a été modifié.\nRelancez avec --apply pour l'exécuter.")
            return 0
        done, errors = apply_moves(root, planned, "dupes --action move")
        print(f"\n{len(done)} doublon(s) déplacé(s) dans {DUPES_DIR}/. Pour annuler : fileorg undo {args.directory}")
        for move, message in errors:
            _err(f"{relposix(move.src, root)} : {message}")
        return 1 if errors else 0

    # action == "delete" : irréversible, donc double garde-fou
    if not args.apply:
        print(f"\nAperçu : {len(extras_all)} doublon(s) seraient SUPPRIMÉS définitivement. "
              "Rien n'a été modifié.\nRelancez avec --apply pour l'exécuter.")
        return 0
    if not args.yes and not _confirm(f"\nSupprimer définitivement {len(extras_all)} fichier(s) ? (irréversible)"):
        print("Annulé. (Hors terminal interactif, ajoutez --yes pour confirmer d'avance.)")
        return 1

    removed, failed = 0, 0
    for extra in extras_all:
        try:
            os.remove(extra)
            removed += 1
        except OSError as exc:
            failed += 1
            _err(f"{relposix(extra, root)} : {exc}")
    print(f"{removed} doublon(s) supprimé(s).")
    return 1 if failed else 0


def cmd_undo(args: argparse.Namespace) -> int:
    root = _resolve_dir(args.directory)
    batch, restored, warnings = undo_last(root)
    if batch is None:
        print("Aucune opération à annuler dans ce dossier.")
        return 0
    print(f"Annulation de l'opération n°{batch['id']} ({batch['command']}) : {restored} fichier(s) restauré(s).")
    for warning in warnings:
        print(f"  Attention : {warning}", file=sys.stderr)
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    root = _resolve_dir(args.directory)
    batches = Journal(root).load()
    if not batches:
        print("Aucun historique pour ce dossier.")
        return 0
    for batch in batches:
        print(f"#{batch['id']}  {batch['time']}  {batch['command']}  ({len(batch['moves'])} fichier(s))")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fileorg",
        description="Organise, dédoublonne et renomme tes fichiers. "
        "Par défaut, rien n'est modifié : ajoute --apply pour exécuter.",
    )
    parser.add_argument("--version", action="version", version=f"fileorg {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="commande")

    def common(p: argparse.ArgumentParser, recursive_flag: bool = True) -> None:
        p.add_argument("directory", help="dossier à traiter")
        p.add_argument("--hidden", action="store_true", help="inclure les fichiers cachés")
        if recursive_flag:
            p.add_argument("-r", "--recursive", action="store_true", help="inclure les sous-dossiers")

    org = sub.add_parser("organize", help="ranger les fichiers par type, date ou extension")
    common(org)
    org.add_argument("--by", choices=MODES, default="type", help="critère de tri (défaut : type)")
    org.add_argument("--config", metavar="FICHIER.json", help="catégories personnalisées (JSON)")
    org.add_argument("--apply", action="store_true", help="exécuter réellement")
    org.set_defaults(func=cmd_organize)

    dup = sub.add_parser("dupes", help="trouver (et traiter) les fichiers en double")
    common(dup, recursive_flag=False)
    dup.add_argument("--flat", action="store_true", help="ne pas descendre dans les sous-dossiers")
    dup.add_argument("--min-size", type=int, default=1, metavar="OCTETS", help="ignorer les fichiers plus petits")
    dup.add_argument("--keep", choices=KEEP_STRATEGIES, default="oldest", help="exemplaire à garder (défaut : oldest)")
    dup.add_argument("--action", choices=("report", "move", "delete"), default="report",
                     help="report = lister, move = ranger dans _Doublons/, delete = supprimer")
    dup.add_argument("--apply", action="store_true", help="exécuter réellement (move/delete)")
    dup.add_argument("--yes", action="store_true", help="ne pas demander confirmation pour delete")
    dup.set_defaults(func=cmd_dupes)

    ren = sub.add_parser("rename", help="renommer des fichiers en lot")
    common(ren)
    ren.add_argument("--pattern", metavar="GLOB", help="ne traiter que ces fichiers, ex. '*.jpg'")
    ren.add_argument("--regex", nargs=2, metavar=("MOTIF", "REMPLACEMENT"), help="remplacement par expression régulière")
    ren.add_argument("--slugify", action="store_true", help="noms propres : minuscules, sans accents ni espaces")
    ren.add_argument("--lower", action="store_true", help="tout passer en minuscules")
    ren.add_argument("--prefix", default="", help="texte ajouté au début du nom")
    ren.add_argument("--suffix", default="", help="texte ajouté avant l'extension")
    ren.add_argument("--template", metavar="MODELE",
                     help="modèle de nom, ex. '{date}_{n:03d}{ext}' (champs : stem, ext, n, date, parent)")
    ren.add_argument("--start", type=int, default=1, help="premier numéro pour {n} (défaut : 1)")
    ren.add_argument("--apply", action="store_true", help="exécuter réellement")
    ren.set_defaults(func=cmd_rename)

    und = sub.add_parser("undo", help="annuler la dernière opération d'un dossier")
    und.add_argument("directory", help="dossier concerné")
    und.set_defaults(func=cmd_undo)

    his = sub.add_parser("history", help="afficher l'historique des opérations d'un dossier")
    his.add_argument("directory", help="dossier concerné")
    his.set_defaults(func=cmd_history)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (NotADirectoryError, RenameError, ValueError, OSError) as exc:
        _err(str(exc))
        return 2
    except KeyboardInterrupt:
        print("\nInterrompu.", file=sys.stderr)
        return 130
