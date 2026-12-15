from datetime import datetime

from fileorg.engine import apply_moves, undo_last
from fileorg.fsutil import iter_files
from fileorg.renamer import RenameError, RenameOptions, plan_rename, slugify

from .helpers import TempDirTestCase


class SlugifyTest(TempDirTestCase):
    def test_slugify(self):
        self.assertEqual(slugify("Relevé Été 2024 (final)"), "releve-ete-2024-final")
        self.assertEqual(slugify("  --  "), "fichier")
        self.assertEqual(slugify("déjà_vu"), "deja-vu")


class RenameTest(TempDirTestCase):
    def rename(self, options, glob=None, recursive=False):
        files = iter_files(self.root, recursive=recursive)
        apply_moves(self.root, plan_rename(files, options, glob), "rename")

    def test_slugify_keeps_extension(self):
        self.make({"Mon Fichier Été.PDF": "x"})
        self.rename(RenameOptions(slugify=True, lower=True))
        self.assertEqual(self.tree(), {"mon-fichier-ete.pdf"})

    def test_prefix_and_suffix(self):
        self.make({"a.txt": "x"})
        self.rename(RenameOptions(prefix="2024_", suffix="_v1"))
        self.assertEqual(self.tree(), {"2024_a_v1.txt"})

    def test_regex(self):
        self.make({"IMG_0001.jpg": "x", "IMG_0002.jpg": "y"})
        self.rename(RenameOptions(regex=(r"IMG_(\d+)", r"photo-\1")))
        self.assertEqual(self.tree(), {"photo-0001.jpg", "photo-0002.jpg"})

    def test_template_with_counter_and_start(self):
        self.make({"b.jpg": "1", "a.jpg": "2", "c.jpg": "3"})
        self.rename(RenameOptions(template="vacances_{n:03d}{ext}", start=10))
        # ordre alphabétique : a -> 010, b -> 011, c -> 012
        self.assertEqual(self.tree(), {"vacances_010.jpg", "vacances_011.jpg", "vacances_012.jpg"})
        self.assertEqual((self.root / "vacances_010.jpg").read_text(), "2")

    def test_template_date_and_parent(self):
        stamp = datetime(2023, 7, 4, 10, 0).timestamp()
        self.make({"photos/a.jpg": "x"}, mtime=stamp)
        self.rename(RenameOptions(template="{date}_{parent}_{stem}{ext}"), recursive=True)
        self.assertEqual(self.tree(), {"photos/2023-07-04_photos_a.jpg"})

    def test_glob_filter(self):
        self.make({"a.jpg": "1", "b.txt": "2"})
        self.rename(RenameOptions(prefix="x_"), glob="*.jpg")
        self.assertEqual(self.tree(), {"x_a.jpg", "b.txt"})

    def test_collision_never_overwrites(self):
        self.make({"A.txt": "1", "a.txt": "2"})
        self.rename(RenameOptions(lower=True))
        self.assertEqual(self.tree(), {"a.txt", "a (1).txt"})
        self.assertEqual(len({(self.root / n).read_text() for n in self.tree()}), 2)

    def test_two_files_to_same_name(self):
        self.make({"a.txt": "1", "b.txt": "2"})
        self.rename(RenameOptions(template="doc{ext}"))
        self.assertEqual(self.tree(), {"doc.txt", "doc (1).txt"})

    def test_unchanged_names_are_skipped(self):
        self.make({"deja-propre.txt": "x"})
        files = iter_files(self.root)
        self.assertEqual(plan_rename(files, RenameOptions(slugify=True)), [])

    def test_undo(self):
        self.make({"Mon Fichier.TXT": "x"})
        self.rename(RenameOptions(slugify=True))
        undo_last(self.root)
        self.assertEqual(self.tree(), {"Mon Fichier.TXT"})

    def test_requires_a_transformation(self):
        self.make({"a.txt": "x"})
        with self.assertRaises(RenameError):
            plan_rename(iter_files(self.root), RenameOptions())

    def test_invalid_regex(self):
        self.make({"a.txt": "x"})
        with self.assertRaises(RenameError):
            plan_rename(iter_files(self.root), RenameOptions(regex=("(", "x")))

    def test_invalid_regex_replacement(self):
        self.make({"a.txt": "x"})
        with self.assertRaises(RenameError):
            plan_rename(iter_files(self.root), RenameOptions(regex=("a", r"\9")))

    def test_invalid_template_field(self):
        self.make({"a.txt": "x"})
        with self.assertRaises(RenameError):
            plan_rename(iter_files(self.root), RenameOptions(template="{inconnu}{ext}"))

    def test_template_cannot_escape_directory(self):
        self.make({"a.txt": "x"})
        with self.assertRaises(RenameError):
            plan_rename(iter_files(self.root), RenameOptions(template="../{stem}{ext}"))
