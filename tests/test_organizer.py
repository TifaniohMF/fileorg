import json
import os
from datetime import datetime

from fileorg.categories import category_for, load_categories
from fileorg.engine import apply_moves, undo_last
from fileorg.organizer import plan_organize

from .helpers import TempDirTestCase


class CategoriesTest(TempDirTestCase):
    def test_category_for(self):
        self.assertEqual(category_for("photo.JPG"), "Images")
        self.assertEqual(category_for("rapport.pdf"), "Documents")
        self.assertEqual(category_for("inconnu.xyz"), "Autres")
        self.assertEqual(category_for("Makefile"), "Autres")

    def test_load_categories(self):
        config = self.root / "cat.json"
        config.write_text(json.dumps({"Factures": ["pdf", ".XLSX"]}), encoding="utf-8")
        self.assertEqual(load_categories(config), {"Factures": {".pdf", ".xlsx"}})

    def test_load_categories_rejects_path_traversal(self):
        config = self.root / "cat.json"
        config.write_text(json.dumps({"../evil": [".txt"]}), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_categories(config)


class OrganizeTest(TempDirTestCase):
    def test_by_type(self):
        self.make({"a.jpg": "x", "b.pdf": "y", "c.xyz": "z"})
        moves = plan_organize(self.root, "type")
        apply_moves(self.root, moves, "organize")
        self.assertEqual(self.tree(), {"Images/a.jpg", "Documents/b.pdf", "Autres/c.xyz"})

    def test_dry_run_plan_does_not_touch_disk(self):
        self.make({"a.jpg": "x"})
        plan_organize(self.root, "type")
        self.assertEqual(self.tree(), {"a.jpg"})

    def test_by_date(self):
        stamp = datetime(2024, 3, 15, 12, 0).timestamp()
        self.make({"a.txt": "x"}, mtime=stamp)
        apply_moves(self.root, plan_organize(self.root, "date"), "organize")
        self.assertEqual(self.tree(), {"2024/2024-03/a.txt"})

    def test_by_ext(self):
        self.make({"a.txt": "x", "LISEZMOI": "y"})
        apply_moves(self.root, plan_organize(self.root, "ext"), "organize")
        self.assertEqual(self.tree(), {"TXT/a.txt", "SANS-EXTENSION/LISEZMOI"})

    def test_unknown_mode(self):
        self.make({"a.txt": "x"})
        with self.assertRaises(ValueError):
            plan_organize(self.root, "n-importe-quoi")

    def test_name_collision_never_overwrites(self):
        self.make({"Images/a.jpg": "ancien", "a.jpg": "nouveau"})
        apply_moves(self.root, plan_organize(self.root, "type"), "organize")
        self.assertEqual(self.tree(), {"Images/a.jpg", "Images/a (1).jpg"})
        self.assertEqual((self.root / "Images/a.jpg").read_text(), "ancien")
        self.assertEqual((self.root / "Images/a (1).jpg").read_text(), "nouveau")

    def test_collision_between_two_sources_in_recursive_mode(self):
        self.make({"x/a.jpg": "1", "y/a.jpg": "2"})
        apply_moves(self.root, plan_organize(self.root, "type", recursive=True), "organize")
        self.assertEqual(self.tree(), {"Images/a.jpg", "Images/a (1).jpg"})

    def test_non_recursive_ignores_subfolders(self):
        self.make({"sub/a.jpg": "1", "b.jpg": "2"})
        apply_moves(self.root, plan_organize(self.root, "type"), "organize")
        self.assertEqual(self.tree(), {"sub/a.jpg", "Images/b.jpg"})

    def test_hidden_files_skipped_unless_requested(self):
        self.make({".secret.txt": "x", "a.txt": "y"})
        self.assertEqual(len(plan_organize(self.root, "type")), 1)
        self.assertEqual(len(plan_organize(self.root, "type", include_hidden=True)), 2)

    def test_already_organized_is_a_noop(self):
        self.make({"Images/a.jpg": "x"})
        self.assertEqual(plan_organize(self.root, "type", recursive=True), [])

    def test_symlinks_are_ignored(self):
        self.make({"a.jpg": "x"})
        os.symlink(self.root / "a.jpg", self.root / "lien.jpg")
        moves = plan_organize(self.root, "type")
        self.assertEqual([m.src.name for m in moves], ["a.jpg"])

    def test_undo_restores_everything_and_removes_empty_folders(self):
        self.make({"a.jpg": "x", "b.pdf": "y"})
        apply_moves(self.root, plan_organize(self.root, "type"), "organize --by type")
        batch, restored, warnings = undo_last(self.root)
        self.assertEqual(restored, 2)
        self.assertEqual(warnings, [])
        self.assertEqual(self.tree(), {"a.jpg", "b.pdf"})
        self.assertFalse((self.root / "Images").exists())
        self.assertFalse((self.root / ".fileorg_journal.json").exists())

    def test_undo_without_history(self):
        batch, restored, _ = undo_last(self.root)
        self.assertIsNone(batch)
        self.assertEqual(restored, 0)

    def test_undo_warns_when_file_missing(self):
        self.make({"a.jpg": "x", "b.pdf": "y"})
        apply_moves(self.root, plan_organize(self.root, "type"), "organize")
        (self.root / "Images/a.jpg").unlink()
        _, restored, warnings = undo_last(self.root)
        self.assertEqual(restored, 1)
        self.assertEqual(len(warnings), 1)

    def test_undo_does_not_overwrite_new_file_at_original_location(self):
        self.make({"a.jpg": "original"})
        apply_moves(self.root, plan_organize(self.root, "type"), "organize")
        self.make({"a.jpg": "nouveau fichier"})
        undo_last(self.root)
        self.assertEqual((self.root / "a.jpg").read_text(), "nouveau fichier")
        self.assertEqual((self.root / "a (1).jpg").read_text(), "original")

    def test_two_operations_undone_in_order(self):
        self.make({"a.jpg": "x"})
        apply_moves(self.root, plan_organize(self.root, "type"), "organize --by type")
        apply_moves(self.root, plan_organize(self.root, "ext", recursive=True), "organize --by ext")
        self.assertEqual(self.tree(), {"JPG/a.jpg"})
        undo_last(self.root)
        self.assertEqual(self.tree(), {"Images/a.jpg"})
        undo_last(self.root)
        self.assertEqual(self.tree(), {"a.jpg"})
