# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

import subprocess
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "tools")]

import catalogue  # noqa: E402
import common  # noqa: E402
from samples import HERE, Case, toml  # noqa: E402


def table(name, one):
    return f"[[{name}]]\n{toml(one)}"


class Catalogue(Case):
    def digest(self):
        return common.digest(self.root / "plugins/sample", common.load_all(self.root)["sample"])

    def test_without_plugins(self):
        self.assertIn("nothing in here yet", catalogue.plugins_page(self.root))
        self.assertIn("Nothing was removed", catalogue.removed_page(self.root))

    def test_an_entry(self):
        self.html(wants=["system"], permissions=[{"name": "system", "why": "Shows the load"}], account="Needs a radio")
        page = catalogue.plugins_page(self.root)
        for words in ("1 entry", "## Fun", "[Sample](plugins/sample)", "https://github.com/mia", "Wants `system`",
                      "Shows the load", "Needs a radio", "Listed", "plugins/sample/preview.png"):
            self.assertIn(words, page)

    def test_a_review_counts_only_for_these_files(self):
        self.html()
        self.write({"reviews.toml": table("reviews", {"id": "sample", "version": "1.0", "digest": self.digest()})})
        self.assertIn("Reviewed at version 1.0", catalogue.plugins_page(self.root))
        self.write({"plugins/sample/sample.usrdeckweb/main.js": "1;\n"})
        self.assertNotIn("Reviewed", catalogue.plugins_page(self.root))

    def test_a_problem_is_stronger_than_a_review(self):
        self.html()
        one = {"id": "sample", "version": "1.0", "digest": self.digest()}
        self.write({"reviews.toml": table("reviews", one), "problems.toml": table("problems", one)})
        self.assertIn("Do not install", catalogue.plugins_page(self.root))
        self.assertNotIn("Reviewed", catalogue.plugins_page(self.root))

    def test_an_entry_can_be_hidden(self):
        self.html()
        self.write({"problems.toml": table("problems", {"id": "sample", "hide": True})})
        self.assertNotIn("sample", catalogue.plugins_page(self.root))

    def test_artwork_says_its_terms(self):
        self.icons(artwork=[{"license": "CC-BY-NC-ND-4.0", "files": ["*"], "author": "Mia", "changed": False,
                             "source": "https://example.org/art",
                             "license_url": "https://creativecommons.org/licenses/by-nc-nd/4.0/"}])
        page = catalogue.plugins_page(self.root)
        for words in ("not for commercial use", "no changed versions", "[Mia](https://example.org/art)", "not changed"):
            self.assertIn(words, page)
        self.assertNotIn("same license", page)

    def test_removed(self):
        self.write({"removed.toml": table("removed", {
            "id": "bad", "name": "Bad", "date": "2026-12-28", "versions": "1.0", "why": "harmful",
            "what": "It sent files away.", "todo": "Delete it."})})
        page = catalogue.removed_page(self.root)
        self.assertIn("It was harmful. It sent files away.", page)

    def test_the_command(self):
        self.html()
        run = [sys.executable, str(HERE / "tools/catalogue.py"), "--root", str(self.root)]
        self.assertEqual(subprocess.run([*run, "--check"], capture_output=True).returncode, 1)
        self.assertEqual(subprocess.run(run, capture_output=True).returncode, 0)
        self.assertEqual(subprocess.run([*run, "--check"], capture_output=True).returncode, 0)
        self.write({"PLUGINS.md": "by hand"})
        self.assertEqual(subprocess.run([*run, "--check"], capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()
