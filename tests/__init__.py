"""Tests de fileorg. Ajoute src/ au chemin pour pouvoir lancer `python -m unittest` sans installer."""

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
