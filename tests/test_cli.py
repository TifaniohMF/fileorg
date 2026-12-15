import contextlib
import io
import json
from unittest import mock

from fileorg import __version__
from fileorg.cli import _confirm, main

from .helpers import TempDirTestCase


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main([str(a) for a in argv])
        except SystemExit as exc:  # argparse
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class CliTest(TempDirTestCase):
    def test_version(self):
        code, out, _ = run("--version")
        self.assertEqual(code, 0)
        self.assertIn(__version__, out)

    def test_organize_is_preview_by_default(self):
        self.make({"a.jpg": "x"})
        code, out, _ = run("organize", self.root)
        self.assertEqual(code, 0)
        self.assertIn("Aperçu", out)
        self.assertEqual(self.tree(), {"a.jpg"})

    def test_organize_apply_then_undo_then_history(self):
        self.make({"a.jpg": "x", "b.pdf": "y"})
        code, out, _ = run("organize", self.root, "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(self.tree(), {"Images/a.jpg", "Documents/b.pdf"})

        code, out, _ = run("history", self.root)
        self.assertIn("organize --by type", out)

        code, out, _ = run("undo", self.root)
        self.assertEqual(code, 0)
        self.assertIn("2 fichier(s) restauré(s)", out)
        self.assertEqual(self.tree(), {"a.jpg", "b.pdf"})

        code, out, _ = run("undo", self.root)
        self.assertIn("Aucune opération", out)

    def test_organize_with_custom_config(self):
        self.make({"facture.pdf": "x", "photo.jpg": "y"})
        config = self.root.parent / (self.root.name + "-cat.json")
        config.write_text(json.dumps({"Factures": [".pdf"]}), encoding="utf-8")
        self.addCleanup(config.unlink)
        run("organize", self.root, "--config", config, "--apply")
        self.assertEqual(self.tree(), {"Factures/facture.pdf", "Autres/photo.jpg"})

    def test_missing_directory(self):
        code, _, err = run("organize", self.root / "nexiste-pas")
        self.assertEqual(code, 2)
        self.assertIn("Erreur", err)

    def test_dupes_report_does_not_modify(self):
        self.make({"a.txt": "meme", "b.txt": "meme"})
        code, out, _ = run("dupes", self.root)
        self.assertEqual(code, 0)
        self.assertIn("1 groupe(s), 1 doublon(s)", out)
        self.assertEqual(self.tree(), {"a.txt", "b.txt"})

    def test_dupes_no_duplicates(self):
        self.make({"a.txt": "1", "b.txt": "2"})
        _, out, _ = run("dupes", self.root)
        self.assertIn("Aucun doublon", out)

    def test_dupes_move_preview_then_apply_then_undo(self):
        self.make({"a.txt": "meme", "b.txt": "meme"}, mtime=1_000_000_000)
        run("dupes", self.root, "--action", "move")
        self.assertEqual(self.tree(), {"a.txt", "b.txt"})

        run("dupes", self.root, "--action", "move", "--apply")
        self.assertEqual(len(self.tree()), 2)
        self.assertEqual(len([p for p in self.tree() if p.startswith("_Doublons/")]), 1)

        run("undo", self.root)
        self.assertEqual(self.tree(), {"a.txt", "b.txt"})

    def test_dupes_delete_requires_apply_and_confirmation(self):
        self.make({"a.txt": "meme", "b.txt": "meme"})

        # Sans --apply : simple aperçu, aucune question posée.
        with mock.patch("fileorg.cli._confirm", side_effect=AssertionError("ne doit pas être appelé")):
            run("dupes", self.root, "--action", "delete")
        self.assertEqual(len(self.tree()), 2)

        # Confirmation refusée : rien n'est supprimé.
        with mock.patch("fileorg.cli._confirm", return_value=False):
            code, _, _ = run("dupes", self.root, "--action", "delete", "--apply")
        self.assertEqual(code, 1)
        self.assertEqual(len(self.tree()), 2)

        # Confirmation acceptée : un seul exemplaire est conservé.
        with mock.patch("fileorg.cli._confirm", return_value=True):
            code, _, _ = run("dupes", self.root, "--action", "delete", "--apply")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.tree()), 1)

    def test_dupes_delete_with_yes_skips_confirmation(self):
        self.make({"a.txt": "meme", "b.txt": "meme"})
        with mock.patch("fileorg.cli._confirm", side_effect=AssertionError("ne doit pas être appelé")):
            code, _, _ = run("dupes", self.root, "--action", "delete", "--apply", "--yes")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.tree()), 1)

    def test_confirm_never_blocks_without_a_terminal(self):
        with mock.patch("sys.stdin") as stdin, mock.patch("builtins.input", side_effect=AssertionError("bloquant")):
            stdin.isatty.return_value = False
            self.assertFalse(_confirm("Supprimer ?"))

    def test_confirm_accepts_yes_in_a_terminal(self):
        with mock.patch("sys.stdin") as stdin, mock.patch("builtins.input", return_value="o"):
            stdin.isatty.return_value = True
            self.assertTrue(_confirm("Supprimer ?"))
        with mock.patch("sys.stdin") as stdin, mock.patch("builtins.input", return_value=""):
            stdin.isatty.return_value = True
            self.assertFalse(_confirm("Supprimer ?"))

    def test_rename_cli(self):
        self.make({"Mon Fichier.TXT": "x"})
        run("rename", self.root, "--slugify", "--apply")
        self.assertEqual(self.tree(), {"mon-fichier.txt"})

    def test_rename_without_option_is_an_error(self):
        self.make({"a.txt": "x"})
        code, _, err = run("rename", self.root)
        self.assertEqual(code, 2)
        self.assertIn("aucune transformation", err)

    def test_rename_template_cli(self):
        self.make({"a.jpg": "1", "b.jpg": "2"})
        run("rename", self.root, "--template", "img_{n:02d}{ext}", "--apply")
        self.assertEqual(self.tree(), {"img_01.jpg", "img_02.jpg"})

    def test_nothing_to_do(self):
        self.make({"Images/a.jpg": "x"})
        _, out, _ = run("organize", self.root, "-r")
        self.assertIn("Rien à faire", out)
