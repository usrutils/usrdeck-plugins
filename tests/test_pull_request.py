# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "tools")]

import after_check  # noqa: E402
import common  # noqa: E402
import merge  # noqa: E402
import pull_request  # noqa: E402
from samples import HERE, TERMS, Case, toml  # noqa: E402

TEMPLATE = (HERE / ".github/pull_request_template.md").read_text(encoding="utf-8")
TICKED = TEMPLATE.replace("- [ ]", "- [x]")
SIGNED = [("a" * 40, "feat: x\n\nSigned-off-by: Mia <mia@" + "example.org>\n")]


class PullRequestCase(Case):
    def setUp(self):
        super().setUp()
        self.base, self.sent = self.root / "base", self.root / "sent"
        self.sent.mkdir()
        self.write({"TERMS.md": f"Version **{TERMS}**\n", ".github/pull_request_template.md": TEMPLATE,
                    "reviews.toml": 'maintainers = ["Owner"]\n', "removed.toml": '[[removed]]\nid = "gone"\n'},
                   self.base)

    def found(self, paths=("plugins/sample/entry.toml",), author="mia", body=TICKED, commits=SIGNED, level="error"):
        request = pull_request.PullRequest(self.base, self.sent, [("M", p) for p in paths], author, body, commits)
        return {f.rule for f in request.run() if f.level == level}

    def make(self, root, at="sample", **more):
        self.html(at, root, **more)


class Sender(PullRequestCase):
    def test_a_new_plugin(self):
        self.make(self.sent)
        self.assertEqual(self.found(), set())
        self.assertIn("new", self.found(level="look"))

    def test_somebody_else(self):
        self.make(self.base)
        self.make(self.sent, version="1.1")
        self.assertEqual(self.found(), set())
        self.assertIn("owner", self.found(author="eve"))
        self.make(self.sent, version="1.1", author="eve")
        self.assertIn("owner", self.found(author="eve"))

    def test_the_name_of_somebody_else(self):
        self.make(self.sent)
        self.assertIn("owner", self.found(author="eve"))

    def test_the_owner_sends_for_an_author_only_with_the_issue(self):
        self.make(self.sent)
        self.assertEqual(self.found(author="owner", body=""), {"terms"})
        self.assertEqual(self.found(author="owner", body="From #12"), set())

    def test_only_maintainers_send_parts_of_usrdeck(self):
        path = ["plugins/weather/entry.toml"]
        self.included(root=self.sent)
        self.assertEqual(self.found(path), {"owner"})
        self.included(root=self.sent, author="owner")
        self.assertEqual(self.found(path, author="owner"), set())
        self.included(root=self.base)
        self.html("weather", self.sent)
        self.assertIn("id", self.found(path))

    def test_maintainers_agree_for_usrutils_themselves(self):
        self.make(self.sent, author="usrutils")
        self.assertEqual(self.found(author="owner"), set())
        self.assertEqual(self.found(author="owner", body="From #12"), {"terms"})
        self.assertIn("owner", self.found(author="eve"))

    def test_deleting(self):
        self.make(self.base)
        self.assertEqual(self.found(), set())
        self.assertEqual(self.found(author="eve"), {"owner"})

    def test_an_id_that_was_removed(self):
        self.make(self.sent, at="gone")
        self.assertIn("removed", self.found(["plugins/gone/entry.toml"]))


class Agreement(PullRequestCase):
    def test_every_box(self):
        self.make(self.sent)
        self.assertIn("terms", self.found(body=""))
        self.assertIn("terms", self.found(body=None))
        self.assertIn("terms", self.found(body=TEMPLATE))
        boxes = pull_request.BOX.findall(TEMPLATE)
        self.assertEqual([key for _, _, key in boxes],
                         ["Rights", "Open source", "Listing", "Preview", "Nothing harmful", "Terms"])
        for _, words, key in boxes:
            problems = pull_request.check_boxes(TICKED.replace("[x] " + words, "[ ] " + words), TEMPLATE)
            self.assertEqual(len(problems), 1)
            self.assertIn(f'"{key}"', problems[0])

    def test_the_words_count(self):
        body = TICKED.replace("I made this myself or have", "I do not have")
        self.assertEqual(len(pull_request.check_boxes(body, TEMPLATE)), 1)
        self.assertEqual(pull_request.check_boxes(TICKED.replace("\n", "\r\n").replace("[x]", "[X]"), TEMPLATE), [])

    def test_the_terms_have_to_be_the_current_ones(self):
        self.make(self.sent, terms="2020-01-01")
        self.assertIn("terms", self.found())

    def test_sign_off(self):
        self.make(self.sent)
        self.assertIn("sign-off", self.found(commits=[("b" * 40, "feat: x")]))


class Files(PullRequestCase):
    def test_scripts_and_a_plugin_at_once(self):
        self.make(self.sent)
        for path in ("tools/check.py", ".github/workflows/check.yml", "README.md", "plugins/README.md"):
            self.assertIn("outside", self.found(["plugins/sample/entry.toml", path]))

    def test_only_the_repository(self):
        self.assertEqual(self.found(["README.md"], body="", commits=[]), set())
        self.assertEqual(self.found(["tools/check.py"], body="", commits=[], level="look"), {"outside"})

    def test_the_catalogue_is_not_written_by_hand(self):
        for name in ("PLUGINS.md", "index.json"):
            self.assertEqual(self.found([name]), {"generated"})

    def test_two_plugins(self):
        self.make(self.sent)
        self.make(self.sent, at="other")
        self.assertIn("outside", self.found(["plugins/sample/a", "plugins/other/a"]))


class Changes(PullRequestCase):
    def test_other_files_need_another_version(self):
        self.make(self.base)
        self.make(self.sent, files={"sample.usrdeckweb/main.js": "2;\n"})
        self.assertIn("version", self.found())

    def test_what_is_new_is_pointed_out(self):
        self.make(self.base)
        self.make(self.sent, version="1.1", wants=["commands"], permissions=[{"name": "commands", "why": "Opens it"}])
        self.assertIn("changed", self.found(level="look"))
        old = {"version": "1", "author": "a", "linked": {"commit": "1"}}
        new = {"version": "2", "author": "b", "linked": {"commit": "2"}, "hosts": [{"name": "x.org", "why": "y"}]}
        self.assertEqual(len(pull_request.compare(old, new)), 3)


class WholeWay(PullRequestCase):
    def test_with_git(self):
        """The same commands as in check.yml, with names that could break a list or a log."""
        name = "plugins/sample/sample.usrdeckweb/a\n::error::b.js"
        run = {"cwd": self.sent, "check": True, "capture_output": True,
               "env": {**os.environ, **{f"GIT_{w}_{k}": v for w in ("AUTHOR", "COMMITTER")
                                        for k, v in (("NAME", "Mia"), ("EMAIL", "mia@" + "example.org"))},
                       "GIT_CONFIG_GLOBAL": "/dev/null"}}

        def git(*arguments):
            return subprocess.run(["git", *arguments], **run).stdout
        git("init", "-q", "-b", "main")
        self.write({"README.md": "x"}, self.sent)
        git("add", "."), git("commit", "-qm", "one"), git("checkout", "-qb", "mine")
        self.make(self.sent)
        self.write({name: "1;\n"}, self.sent)
        git("add", "."), git("commit", "-qsm", "feat: $(id) `id`\n\nSigned"), git("checkout", "-q", "main")
        git("merge", "-q", "--no-ff", "-m", "merge", "mine")
        (self.root / "changes").write_bytes(git("diff", "--no-renames", "--name-status", "-z", "HEAD^1", "HEAD"))
        (self.root / "commits").write_bytes(git("log", "--format=%H%x00%B%x00", "HEAD^1..HEAD^2"))
        (self.root / "event").write_text(json.dumps({"pull_request": {"user": {"login": "mia"}, "body": TICKED}}))
        done = subprocess.run(
            [sys.executable, "-I", str(HERE / "tools/pull_request.py"), "--base", str(self.base), "--submission",
             str(self.sent), "--changes", str(self.root / "changes"), "--commits", str(self.root / "commits"),
             "--event", str(self.root / "event"), "--summary", str(self.root / "summary")],
            capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn("[name]", done.stdout)
        self.assertNotIn("sign-off", done.stdout)
        self.assertNotIn("\n::", done.stdout)
        self.assertNotIn("\n::", (self.root / "summary").read_text())


class After(unittest.TestCase):
    entry = {"kind": "native", "category": "fun", "platforms": ["linux"], "license": "MIT",
             "permissions": [{"name": "commands", "why": "x"}, {"name": "network:x.org", "why": "y"}]}

    def labels(self, ids=("sample",), others=(), entry=None, listed=(), good=True, current=(), same=False):
        entries = {name: self.entry if entry is None else entry for name in ids}
        return after_check.labels_for(ids, others, entries, listed, good, set(current), same)

    def test_a_new_one(self):
        self.assertEqual(self.labels(), {
            "type: submission", "kind: native", "category: fun", "platform: linux", "license: ok", "care: native",
            "care: commands", "care: network", "priority: 5 new", "state: needs review"})

    def test_strange_entries(self):
        for entry in ({}, {"kind": ["x"], "category": 1, "platforms": 5, "permissions": "x", "hosts": [1],
                           "license": 3, "artwork": [1]}, {"kind": "best", "artwork": "x"}):
            self.assertIn("license: problem", self.labels(entry=entry))

    def test_an_approval_is_only_for_these_files(self):
        self.assertIn("state: approved", self.labels(current=["state: approved"], same=True))
        self.assertIn("state: needs review", self.labels(current=["state: approved"], same=False))
        self.assertIn("state: changes wanted", self.labels(current=["state: approved"], same=True, good=False))

    def test_labels_of_people_stay(self):
        some = self.labels(current=["priority: 2 security", "question", "kind: html"], listed=["sample"])
        self.assertTrue({"priority: 2 security", "question", "type: update"} <= some)
        self.assertFalse({"priority: 4 update", "kind: html"} & some)

    def test_the_comment_remembers_the_commit(self):
        for commit in ("a" * 40, "b" * 64):
            text = after_check.comment_for(commit, {}, 5, [], False)
            self.assertEqual(after_check.commit_in(text), commit)
            self.assertEqual(after_check.commit_in(text.replace("\n", "\r\n")), commit)

    def test_a_merge_approves_the_pull_request(self):
        pull = {"number": 7, "merged_at": "now", "base": {"ref": "main"},
                "labels": [{"name": "kind: html"}, {"name": "state: needs review"}]}
        answers, sent = [[], [pull]], []

        def api(path, method="GET", data=None):
            return answers.pop(0) if method == "GET" else sent.append((path, data["labels"]))
        with mock.patch.object(after_check, "api", api):
            after_check.after_merge({"after": "a" * 64}, wait=lambda _: None)
        self.assertEqual(sent, [(f"{after_check.PLACE}/issues/7/labels", ["kind: html", "state: approved"])])

    def test_only_the_repository(self):
        self.assertEqual(self.labels(ids=(), others=["tools/check.py"]),
                         {"type: repository", "care: repository files", "state: needs review"})

    def test_all_labels_exist(self):
        import labels
        names = {one["name"] for one in labels.wanted()}
        self.assertEqual(self.labels() | self.labels(ids=(), others=["x"], good=False), (
            self.labels() | self.labels(ids=(), others=["x"], good=False)) & names)

    def test_the_comment_has_no_words_of_strangers(self):
        text = after_check.comment_for("a" * 40, {"Rules": "success", "Scans": "failure", "Evil @all": "success"}, 5,
                                       ["new server: <b>@eve</b> [x](https://x.org)"], True)
        for bad in ("Evil", "<b>", "[x]", " @eve", "https://x.org"):
            self.assertNotIn(bad, text)
        self.assertIn("workflows or scripts", text)
        self.assertIn("Something to fix", text)


class Weekly(Case):
    def test_only_names_of_the_collection_come_back(self):
        self.html()
        listed = common.load_all(self.root)
        self.write({"found/problems-a/problems-clamav.json": json.dumps(
            [{"id": "sample", "rule": "virus"}, {"id": "../../etc"}, {"id": 'x"\n[[reviews]]'}, "no", {"id": None}])})
        self.assertEqual(after_check.read_problems(self.root / "found", listed), ["sample"])
        self.assertEqual(after_check.read_problems(self.root / "nothing", listed), [])

    def test_a_warning_comes_once(self):
        self.html()
        self.write({"problems.toml": "# Text\n"})
        self.assertEqual(merge.add_warnings(["sample"], self.root), ["sample"])
        self.assertEqual(merge.add_warnings(["sample"], self.root), [])
        some = common.read_toml(self.root / "problems.toml")[0]["problems"]
        self.assertEqual([one["id"] for one in some], ["sample"])


if __name__ == "__main__":
    unittest.main()
