# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

import hashlib
import json
import os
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

    def git(self, *arguments):
        names = {f"GIT_{who}_{key}": value for who in ("AUTHOR", "COMMITTER")
                 for key, value in (("NAME", "Mia"), ("EMAIL", "mia@" + "example.org"), ("DATE", "@1800000000 +0200"))}
        done = subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True, text=True,
                              env={**os.environ, **names, "GIT_CONFIG_GLOBAL": "/dev/null"})
        return done.stdout.strip()

    def save(self):
        if not (self.root / ".git").exists():
            self.git("init", "-q", "-b", "main")
        self.git("add", "."), self.git("commit", "-qm", "x")
        return self.git("rev-parse", "HEAD")

    def index(self):
        return json.loads(catalogue.pages(self.root)["index.json"])

    def test_the_index(self):
        self.html(wants=["system"], permissions=[{"name": "system", "why": "Shows the load"}],
                  files={"README.md": "Not for the folder\n"})
        (self.root / "plugins/sample/sample.usrdeckweb/main.js").chmod(0o755)
        commit = self.save()
        index = self.index()
        self.assertEqual((index["format"], index["commit"], index["date"]), (1, commit, "2027-01-15T08:00:00Z"))
        self.assertTrue(index["files"].endswith(f"/{commit}/"))
        one = index["plugins"][0]
        self.assertEqual(one["permissions"], [{"name": "system", "why": "Shows the load"}])
        self.assertEqual((one["reviewed"], one["problem"], one["linked"]), (None, None, None))
        self.assertEqual({f["path"].removeprefix(one["base"]) for f in one["files"]},
                         {"LICENSE", "index.html", "main.js", "widget.toml"})
        for file in [*one["files"], one["preview"]]:
            data = (self.root / file["path"]).read_bytes()
            self.assertEqual((file["size"], file["sha256"]), (len(data), hashlib.sha256(data).hexdigest()))
            self.assertEqual(file.get("executable", False), file["path"].endswith("main.js"))

    def test_the_index_names_the_commit_with_the_files(self):
        self.html()
        commit = self.save()
        self.write({"PLUGINS.md": "x", "index.json": "x"})
        self.save()
        self.assertEqual(self.index()["commit"], commit)
        # Two branches with one plugin each: only the merge has both.
        self.git("checkout", "-qb", "other")
        self.html(at="second")
        self.save()
        self.git("checkout", "-q", "main")
        self.html(at="third")
        self.save()
        self.git("merge", "-q", "--no-ff", "-m", "merge", "other")
        index = self.index()
        self.assertEqual(index["commit"], self.git("rev-parse", "HEAD"))
        self.assertEqual([one["id"] for one in index["plugins"]], ["sample", "second", "third"])

    def test_the_index_needs_the_files_in_git(self):
        self.write({"README.md": "x"})
        self.save()
        self.assertEqual(self.index()["plugins"], [])
        self.html()
        with self.assertRaises(SystemExit):
            self.index()

    def test_the_index_knows_problems_reviews_and_removed(self):
        self.html()
        self.save()
        one = {"id": "sample", "version": "1.0", "digest": self.digest(), "date": "2026-12-28"}
        gone = {"id": "bad", "name": "Bad", "date": "2026-12-28", "versions": "1.0", "why": "harmful", "what": "a",
                "todo": "b"}
        self.write({"reviews.toml": table("reviews", one), "removed.toml": table("removed", gone), "problems.toml":
                    table("problems", {"id": "sample", "digest": self.digest(), "since": "2026-12-28", "text": "Odd"})})
        index = self.index()
        self.assertEqual(index["plugins"][0]["reviewed"], {"version": "1.0", "date": "2026-12-28"})
        self.assertEqual(index["plugins"][0]["problem"], {"since": "2026-12-28", "text": "Odd"})
        self.assertEqual(index["removed"], [gone])
        self.write({"problems.toml": table("problems", {"id": "sample", "hide": True})})
        self.assertEqual(self.index()["plugins"], [])

    def test_the_approval_of_the_owner_is_no_review(self):
        self.html(tested=["linux"])
        one = {"id": "sample", "version": "1.0", "digest": self.digest(), "by": "owner", "date": "2026-12-28",
               "tested": ["linux"]}

        def approve(**change):
            self.write({"reviews.toml": 'maintainers = ["owner"]\n' + table("approvals", {**one, **change})})
        approve()
        self.save()
        page, index = catalogue.plugins_page(self.root), self.index()["plugins"][0]
        self.assertIn("Approved by usrutils at version 1.0, tested on Linux", page)
        self.assertNotIn("Reviewed", page)
        self.assertEqual((index["approved"], index["reviewed"]),
                         ({"version": "1.0", "date": "2026-12-28", "tested": ["linux"]}, None))
        for bad in ({"by": "eve"}, {"tested": []}, {"tested": ["linux", "windows"]}):
            with self.subTest(bad), self.assertRaises(SystemExit):
                approve(**bad)
                catalogue.plugins_page(self.root)
        approve()
        self.write({"plugins/sample/sample.usrdeckweb/main.js": "1;\n"})
        self.assertNotIn("Approved", catalogue.plugins_page(self.root))

    def test_a_link_has_no_files(self):
        source = "https://github.com/mia/sample"
        link = {"source": source, "commit": "a" * 40, "sha256": "b" * 64,
                "file": f"{source}/releases/download/v1.0/sample.zip"}
        gone = {"sample.usrdeckweb/" + n: None for n in ("widget.toml", "index.html", "main.js", "LICENSE")}
        self.html(kind="compiled", files=gone, linked=link)
        self.save()
        one = self.index()["plugins"][0]
        self.assertEqual((one["folder"], one["base"], one["files"], one["linked"]), (None, None, [], link))

    def test_a_part_of_usrdeck(self):
        self.included(hosts=[{"name": "*", "why": "Covers"}])
        self.html()
        self.save()
        page = catalogue.plugins_page(self.root)
        for words in ("1 entry so far", "Comes with usrdeck, nothing to install", "Uses any server: Covers",
                      "[Guide](https://deck.usrutils.org/guide/weather/)"):
            self.assertIn(words, page)
        self.assertEqual(page.count("[Weather](plugins/weather)"), 1)
        self.assertLess(page.index("[Sample]"), page.index("## Comes with usrdeck"))
        one = self.index()["plugins"][1]
        self.assertEqual((one["kind"], one["folder"], one["base"], one["files"], one["linked"]),
                         ("included", None, None, [], None))
        self.write({"problems.toml": table("problems", {"id": "weather", "digest": common.digest(
            self.root / "plugins/weather", common.load_all(self.root)["weather"])})})
        self.assertIn("Do not use it", catalogue.plugins_page(self.root))

    def test_the_command(self):
        self.html()
        self.save()
        run = [sys.executable, str(HERE / "tools/catalogue.py"), "--root", str(self.root)]
        self.assertEqual(subprocess.run([*run, "--check"], capture_output=True).returncode, 1)
        self.assertEqual(subprocess.run(run, capture_output=True).returncode, 0)
        self.assertEqual(subprocess.run([*run, "--check"], capture_output=True).returncode, 0)
        for name in ("PLUGINS.md", "index.json"):
            self.write({name: "by hand"})
            self.assertEqual(subprocess.run([*run, "--check"], capture_output=True).returncode, 1)
            subprocess.run(run, capture_output=True, check=True)


if __name__ == "__main__":
    unittest.main()
