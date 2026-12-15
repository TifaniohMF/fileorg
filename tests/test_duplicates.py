import os

from fileorg.duplicates import find_duplicates
from fileorg.engine import Move, apply_moves, undo_last
from fileorg.fsutil import DUPES_DIR, iter_files

from .helpers import TempDirTestCase


class DuplicatesTest(TempDirTestCase):
    def find(self, **kwargs):
        return find_duplicates(iter_files(self.root, recursive=True), **kwargs)

    def test_finds_identical_files(self):
        self.make({"a.txt": "contenu", "sous/b.txt": "contenu", "c.txt": "autre"})
        groups = self.find()
        self.assertEqual(len(groups), 1)
        names = sorted(p.name for p in groups[0].files)
        self.assertEqual(names, ["a.txt", "b.txt"])

    def test_same_size_different_content_is_not_duplicate(self):
        self.make({"a.txt": "abcd", "b.txt": "abce"})
        self.assertEqual(self.find(), [])

    def test_same_beginning_different_end_is_not_duplicate(self):
        big = b"x" * 200_000
        self.make({"a.bin": big + b"A", "b.bin": big + b"B"})
        self.assertEqual(self.find(), [])

    def test_large_identical_files_are_found(self):
        big = os.urandom(300_000)
        self.make({"a.bin": big, "b.bin": big})
        self.assertEqual(len(self.find()), 1)

    def test_empty_files_ignored_by_default(self):
        self.make({"a.txt": "", "b.txt": ""})
        self.assertEqual(self.find(), [])

    def test_min_size(self):
        self.make({"a.txt": "xx", "b.txt": "xx"})
        self.assertEqual(len(self.find(min_size=1)), 1)
        self.assertEqual(self.find(min_size=10), [])

    def test_hard_links_are_not_reported(self):
        self.make({"a.txt": "contenu"})
        os.link(self.root / "a.txt", self.root / "lien.txt")
        self.assertEqual(self.find(), [])

    def test_wasted_space_and_ordering(self):
        self.make({
            "p1.txt": "pp", "p2.txt": "pp",
            "g1.txt": "g" * 100, "g2.txt": "g" * 100, "g3.txt": "g" * 100,
        })
        groups = self.find()
        self.assertEqual([g.wasted for g in groups], [200, 2])

    def test_keep_strategies(self):
        self.make({"vieux.txt": "x"}, mtime=1_000_000_000)
        self.make({"recent.txt": "x"}, mtime=1_700_000_000)
        group = self.find()[0]
        self.assertEqual(group.split("oldest")[0].name, "vieux.txt")
        self.assertEqual(group.split("newest")[0].name, "recent.txt")
        self.assertEqual(group.split("shortest")[0].name, "vieux.txt")
        with self.assertRaises(ValueError):
            group.split("n-importe-quoi")

    def test_move_to_duplicates_folder_and_undo(self):
        self.make({"a.txt": "contenu", "sous/b.txt": "contenu"}, mtime=1_000_000_000)
        group = self.find()[0]
        keeper, extras = group.split("oldest")
        moves = [Move(e, self.root / DUPES_DIR / e.relative_to(self.root)) for e in extras]
        apply_moves(self.root, moves, "dupes --action move")
        self.assertEqual(len(self.tree()), 2)
        self.assertTrue(keeper.exists())
        self.assertEqual(len([p for p in self.tree() if p.startswith(DUPES_DIR + "/")]), 1)
        undo_last(self.root)
        self.assertEqual(self.tree(), {"a.txt", "sous/b.txt"})

    def test_duplicates_folder_is_excluded_from_scan(self):
        self.make({"a.txt": "x", f"{DUPES_DIR}/a.txt": "x"})
        files = list(iter_files(self.root, recursive=True, exclude_dirs=(DUPES_DIR,)))
        self.assertEqual([f.name for f in files], ["a.txt"])
        self.assertEqual(find_duplicates(files), [])
