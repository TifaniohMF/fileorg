"""Catégories de fichiers (par extension) utilisées pour le tri par type."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional, Set

OTHER = "Autres"

DEFAULT_CATEGORIES: Dict[str, Set[str]] = {
    "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".tiff", ".ico"},
    "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"},
    "Audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".opus"},
    "Documents": {".pdf", ".doc", ".docx", ".odt", ".txt", ".rtf", ".md", ".tex", ".epub"},
    "Tableurs": {".xls", ".xlsx", ".ods", ".csv", ".tsv"},
    "Presentations": {".ppt", ".pptx", ".odp", ".key"},
    "Archives": {".zip", ".tar", ".gz", ".bz2", ".xz", ".7z", ".rar", ".tgz"},
    "Code": {
        ".py", ".js", ".ts", ".c", ".h", ".cpp", ".java", ".sh",
        ".html", ".css", ".json", ".yml", ".yaml", ".sql", ".ipynb",
    },
    "Programmes": {".exe", ".msi", ".apk", ".deb", ".rpm", ".appimage", ".dmg"},
}


def build_lookup(categories: Optional[Dict[str, Set[str]]] = None) -> Dict[str, str]:
    """Construit un dictionnaire extension -> catégorie."""
    categories = categories if categories is not None else DEFAULT_CATEGORIES
    lookup: Dict[str, str] = {}
    for name, extensions in categories.items():
        for ext in extensions:
            lookup[ext.lower()] = name
    return lookup


def category_for(path: Path, lookup: Optional[Dict[str, str]] = None) -> str:
    """Retourne la catégorie d'un fichier d'après son extension."""
    lookup = lookup if lookup is not None else build_lookup()
    return lookup.get(Path(path).suffix.lower(), OTHER)


def load_categories(path) -> Dict[str, Set[str]]:
    """Charge des catégories personnalisées depuis un fichier JSON.

    Format attendu : {"Photos": [".jpg", ".png"], "Factures": [".pdf"]}
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("le fichier de catégories doit contenir un objet JSON")

    result: Dict[str, Set[str]] = {}
    for name, extensions in data.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("nom de catégorie invalide")
        if "/" in name or "\\" in name or name in {".", ".."}:
            raise ValueError(f"nom de catégorie interdit : {name!r}")
        if not isinstance(extensions, list) or not all(isinstance(e, str) for e in extensions):
            raise ValueError(f"la catégorie {name!r} doit être une liste d'extensions")
        result[name] = {(e if e.startswith(".") else "." + e).lower() for e in extensions}
    return result
