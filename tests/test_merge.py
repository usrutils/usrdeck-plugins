# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""The whole way of a merge, with a repository in a temporary folder instead of GitHub."""

import contextlib
import io
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "tools")]

import merge  # noqa: E402
from samples import HERE, TERMS, Case  # noqa: E402
from test_pull_request import TEMPLATE, TICKED  # noqa: E402

MIA = {"GIT_AUTHOR_NAME": "Mia", "GIT_AUTHOR_EMAIL": "mia@" + "example.org", "GIT_COMMITTER_NAME": "Mia",
       "GIT_COMMITTER_EMAIL": "mia@" + "example.org"}
OWNER = ["Olga", "olga@" + "example.org"]


class MergeCase(Case):
    def setUp(self):
        super().setUp()
        self.work, self.remote = self.root / "work", self.root / "remote.git"
        self.write({"TERMS.md": f"Version **{TERMS}**\n", ".github/pull_request_template.md": TEMPLATE,
                    "reviews.toml": 'maintainers = ["owner"]\n', "removed.toml": "", "problems.toml": "",
                    "plugins/README.md": "x\n"}, self.work)
        shutil.copytree(HERE / "tools", self.work / "tools", ignore=shutil.ignore_patterns("__pycache__"))
        self.git("init", "-q", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "first")
        subprocess.run(["git", "clone", "-q", "--bare", str(self.work), str(self.remote)], check=True)
        self.git("remote", "add", "origin", str(self.remote))
        self.pull = {"number": 7, "title": "Sample", "body": TICKED, "state": "open", "draft": False, "mergeable": True,
                     "merged_at": None, "merge_commit_sha": None, "base": {"ref": "main"}, "user": {"login": "mia"}}
        self.run_of_check = {"id": 5, "run_number": 9, "path": merge.CHECK, "status": "completed", "conclusion": "success"}
        self.jobs = [{"name": "Result", "conclusion": "success"}]
        self.is_admin = True

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.work, env={**os.environ, **MIA}, capture_output=True,
                              text=True, check=True).stdout.strip()

    def send(self, message="feat: sample", **entry):
        self.git("switch", "-q", "-C", "sent", "main")
        self.html(root=self.work, **entry)
        self.commit(message)

    def commit(self, message="feat: sample"):
        self.git("add", ".")
        self.git("commit", "-q", "-s", "-m", message)
        self.git("push", "-q", "-f", "origin", "HEAD:refs/pull/7/head")
        self.pull["head"] = {"sha": self.git("rev-parse", "HEAD")}
        self.run_of_check["head_sha"] = self.pull["head"]["sha"]

    def api(self, path, *_, **__):
        if path == merge.PLACE:
            return {"permissions": {"admin": self.is_admin}}
        if "/pulls/" in path:
            return dict(self.pull)
        if "/jobs" in path:
            return {"jobs": self.jobs}
        if "/actions/runs" in path:
            return {"workflow_runs": [self.run_of_check]}
        return {"object": {"sha": self.on_main("rev-parse", "main")}}

    def merged(self, number, commit):
        """What GitHub does."""
        self.assertEqual((number, commit), (7, self.pull["head"]["sha"]))
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--squash", commit)
        self.git("commit", "-q", "-m", "feat: sample")
        self.git("push", "-q", "origin", "main")
        self.pull |= {"merged_at": "now", "merge_commit_sha": self.git("rev-parse", "HEAD")}

    def on_main(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.remote, capture_output=True, text=True, check=True).stdout.strip()

    def start(self, *arguments, answer="y"):
        """Gives the exit code and everything that was printed."""
        out = io.StringIO()
        live = mock.MagicMock()
        live.return_value.__enter__.return_value.read = lambda _: self.on_main("show", "main:index.json").encode() + b"\n"
        with mock.patch.multiple(merge, REMOTE=str(self.remote), api=self.api, merge=self.merged, who=lambda: OWNER), \
                mock.patch("urllib.request.urlopen", live), mock.patch("time.sleep"), \
                mock.patch("builtins.input", lambda _: answer), mock.patch.object(sys, "argv", ["merge.py", *arguments]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = merge.main()
        return code, out.getvalue()

    def assertStops(self, words, *arguments, **more):
        before = self.on_main("rev-parse", "main")
        code, text = self.start(*(arguments or ["7"]), **more)
        self.assertEqual(code, 1, text)
        self.assertIn(words, text)
        self.assertEqual(self.on_main("rev-parse", "main"), before)


class Merge(MergeCase):
    def test_the_whole_way(self):
        self.send(permissions=[{"name": "system", "why": "Shows the load"}], wants=["system"])
        code, text = self.start("7")
        self.assertEqual(code, 0, text)
        for words in ("sample (new)", "author       mia", "system: Shows the load", "is new in the collection", "It is live"):
            self.assertIn(words, text)
        self.assertIn("[Sample](plugins/sample)", self.on_main("show", "main:PLUGINS.md"))
        self.assertEqual(self.on_main("log", "-1", "--format=%an <%ae>%n%B", "main"),
                         "Olga <{0}>\ndocs: update the catalogue\n\nSigned-off-by: Olga <{0}>".format(OWNER[1]))
        self.assertIn("is merged already", self.start("7")[1])
        code, text = self.start("--list")
        self.assertEqual(code, 0, text)
        self.assertIn("is current", text)

    def test_no_is_no(self):
        self.send()
        self.assertStops("Nothing was merged", answer="")

    def test_only_a_green_result_of_this_commit(self):
        self.send()
        for change, words in (({"head_sha": "a" * 40}, "did not run"), ({"status": "in_progress"}, "still running"),
                              ({"conclusion": "failure"}, "not green"), ({"path": ".github/workflows/x.yml"}, "did not run")):
            with self.subTest(words), mock.patch.dict(self.run_of_check, change):
                self.assertStops(words)
        self.jobs = [{"name": "Result", "conclusion": "skipped"}]
        self.assertStops("not green")

    def test_our_rules_count_again(self):
        self.send()
        self.pull["body"] = TEMPLATE
        self.assertStops("is not ticked")

    def test_a_change_after_the_question(self):
        self.send()
        answers = [dict(self.pull), {**self.pull, "body": TICKED + "more"}]
        with mock.patch.object(merge, "read_pull", lambda _: answers.pop(0)):
            self.assertStops("has changed in the meantime")

    def test_links_are_not_written(self):
        self.send()
        (self.work / "plugins/sample/sample.usrdeckweb/x.txt").symlink_to("/etc/hostname")
        self.commit()
        self.assertStops("is a link")

    def test_no_control_characters_in_the_terminal(self):
        self.send()
        self.pull["title"] = "Nice\x1b[2J\r\u202eevil"
        text = self.start("7", answer="n")[1]
        self.assertIn("Nice\\x1b[2J", text)
        for bad in "\x1b\r\u202e":
            self.assertNotIn(bad, text)

    def test_other_states_and_accounts(self):
        self.send()
        for change, words in (({"draft": True}, "draft"), ({"base": {"ref": "x"}}, "not for main"),
                              ({"mergeable": False}, "conflict")):
            with self.subTest(words), mock.patch.dict(self.pull, change):
                self.assertStops(words)
        self.is_admin = False
        self.assertStops("not an admin")

    def test_old_scripts_are_not_used(self):
        self.send()
        self.git("switch", "-q", "main")
        self.write({"tools/more.py": "1\n"}, self.work)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "more")
        self.git("push", "-q", "origin", "main")
        self.assertStops("git pull")


class Save(MergeCase):
    def test_a_push_that_is_refused(self):
        hook = self.remote / "hooks/pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\necho no >&2\nexit 1\n")
        hook.chmod(0o755)
        self.assertStops("may bypass the rules", "--list")
        hook.unlink()
        self.assertEqual(self.start("--list")[0], 0)

    def test_somebody_was_faster(self):
        real, turns = merge.git, []

        def slow(root, *arguments, **more):
            if arguments[0] == "push" and not turns:
                turns.append(1)
                self.write({"README.md": "x"}, self.work)
                self.git("add", ".")
                self.git("commit", "-q", "-m", "other")
                self.git("push", "-q", "origin", "main")
            return real(root, *arguments, **more)
        with mock.patch.object(merge, "git", slow):
            code, text = self.start("--list")
        self.assertEqual(code, 0, text)
        self.assertEqual(self.on_main("log", "--format=%s", "main").split("\n"), ["docs: update the catalogue", "other", "first"])

    def test_a_warning(self):
        self.html(root=self.work)
        self.commit()
        self.git("push", "-q", "origin", "HEAD:main")
        self.assertStops("There is no plugin", "--problem", "nothing")
        self.assertStops("Nothing was changed", "--problem", "sample", answer="n")
        code, text = self.start("--problem", "sample", "--text", 'It is "odd"')
        self.assertEqual(code, 0, text)
        self.assertIn("Problem found", self.on_main("show", "main:PLUGINS.md"))
        self.assertIn('It is \\"odd\\"', self.on_main("show", "main:index.json"))


if __name__ == "__main__":
    unittest.main()
