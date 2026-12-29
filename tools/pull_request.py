#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Checks a pull request: the plugin in it, who sent it, and what changed since the version before.

This script and everything it reads as a rule come from the main branch. The files, the text and
the names of the pull request are only data.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check  # noqa: E402
import common  # noqa: E402
import results  # noqa: E402
from common import Finding  # noqa: E402

GENERATED = {"PLUGINS.md", "REMOVED.md", "index.json"}
TEMPLATE = Path(".github/pull_request_template.md")
BOX = re.compile(r"^\s*[-*]\s+\[([ xX])\]\s+(\*\*([^*:]+):\*\*.*?)\s*$", re.M)
ISSUE = re.compile(r"https://github\.com/usrutils/usrdeck-plugins/issues/\d+|(?<![\w/])#\d+\b")
SIGNED = re.compile(r"^Signed-off-by: \S.* <[^<>\s]+@[^<>\s]+>\s*$", re.M)


def read_changes(data):
    """Of `git diff --no-renames --name-status -z`."""
    parts = data.decode("utf-8", "replace").split("\0")
    return [(status, path) for status, path in zip(parts[::2], parts[1::2])]


def sort_paths(paths):
    """The plugins that change, and all files that belong to none."""
    ids, others = set(), []
    for path in paths:
        parts = path.split("/")
        if len(parts) > 2 and parts[0] == "plugins":
            ids.add(parts[1])
        else:
            others.append(path)
    return sorted(ids), sorted(others)


def check_boxes(body, template):
    """Every box of the template has to be there with the same words, and ticked."""
    ticked = {" ".join(words.split()) for mark, words, _ in BOX.findall(body or "") if mark in "xX"}
    problems = []
    for _, words, key in BOX.findall(template):
        if " ".join(words.split()) not in ticked:
            problems.append(f"the box \"{key}\" in the text of the pull request is not ticked, or its "
                            "words were changed. Without it the plugin cannot be listed")
    return problems


def compare(old, new):
    """What a reviewer should look at again. Only the parts that matter for trust."""
    notes = []
    before = f"since version {old.get('version')}"
    for what, names in (("permission", common.permission_names), ("server", common.host_names)):
        for name in sorted(set(map(str, names(new))) - set(map(str, names(old)))):
            notes.append(f"new {what} {before}: {name}")
    for key in ("author", "license", "kind", "source"):
        if old.get(key) != new.get(key):
            notes.append(f"another {key} {before}: {old.get(key)} is now {new.get(key)}")
    for key in ("source", "commit", "file"):
        a, b = (e.get("linked") if isinstance(e.get("linked"), dict) else {} for e in (old, new))
        if a.get(key) != b.get(key):
            notes.append(f"another {key} of the link {before}")
    return notes


class PullRequest:
    def __init__(self, base, submission, changes, author, body, commits):
        self.base, self.submission = Path(base), Path(submission)
        self.changes, self.author, self.body = changes, author, body
        self.commits = commits
        self.findings = []
        settings, problem = common.read_toml(self.base / "reviews.toml", common.MIB)
        if problem:
            raise SystemExit(f"reviews.toml {problem}")
        self.exceptions = settings.get("exceptions", [])
        self.is_maintainer = author.lower() in {m.lower() for m in settings.get("maintainers", [])}
        self.removed = {r.get("id") for r in
                        common.read_toml(self.base / "removed.toml", common.MIB)[0].get("removed", [])}
        self.listed = common.load_all(self.base)

    def add(self, level, rule, path, message):
        self.findings.append(Finding(level, rule, path, 0, message))

    def run(self):
        ids, others = sort_paths(path for _, path in self.changes)
        for path in others:
            if path in GENERATED:
                self.add("error", "generated", path, "is written by a script at each merge. Leave it as it is")
        others = [path for path in others if path not in GENERATED]
        if ids and others:
            for path in others:
                self.add("error", "outside", path, "does not belong to the plugin. Send changes of the "
                                                   "repository itself in a pull request of their own")
        else:
            for path in others:
                self.add("look", "outside", path, "is a part of the repository itself. The owner has to look at it"
                         + (", and the checks of this pull request may be changed by it"
                            if path.startswith((".github/", "tools/")) else ""))
        if len(ids) > 1 and not self.is_maintainer:
            self.add("error", "outside", "plugins", f"changes {len(ids)} plugins. Send one pull request for each")
        for name in ids:
            self.check_one(name)
        if ids:
            self.check_agreement(ids)
        return self.findings

    def check_one(self, name):
        path = f"plugins/{name}/entry.toml"
        old = self.listed.get(name)
        is_owner = old is None or str(old.get("author", "")).lower() == self.author.lower()
        if not is_owner and not self.is_maintainer:
            self.add("error", "owner", path, f"{name} belongs to somebody else. Ask the author, or choose "
                                             "another id")
        if not (self.submission / "plugins" / name).is_dir():
            self.add("look", "removal", path, f"removes {name} from the collection")
            return
        self.findings += check.check_plugin(self.submission, name, self.exceptions)
        new, problem = common.read_toml(self.submission / path)
        if problem:
            return
        if new.get("kind") == "included" and not self.is_maintainer:
            self.add("error", "owner", path, "the kind included is for plugins that are a part of usrdeck. Only "
                                             "maintainers send those")
        author = str(new.get("author", ""))
        if author.lower() != self.author.lower() and not self.is_maintainer:
            self.add("error", "owner", path, "author has to be the name of the account that sends this")
        if name in self.removed:
            self.add("error" if not self.is_maintainer else "look", "removed", path,
                     f"{name} was removed from the collection. REMOVED.md says why. Write an issue first")
        if new.get("terms") != common.terms_version(self.base):
            self.add("error", "terms", path, f"terms has to be \"{common.terms_version(self.base)}\", the "
                                             "version of TERMS.md that counts now")
        if old is None:
            self.check_new(name, path, new)
            return
        for note in compare(old, new):
            self.add("look", "changed", path, note)
        old_folder, new_folder = (r / "plugins" / name for r in (self.base, self.submission))
        if old.get("version") == new.get("version") and \
                common.digest(old_folder, old) != common.digest(new_folder, new):
            self.add("error", "version", path, "the files are different, so the version has to be a new one")

    def check_new(self, name, path, new):
        self.add("look", "new", path, "is new in the collection")
        for other, entry in self.listed.items():
            if other.replace("-", "") == name.replace("-", ""):
                self.add("look", "name", path, f"its id is almost the same as {other}")
            if str(entry.get("name", "")).lower() == str(new.get("name", "")).lower():
                self.add("look", "name", path, f"has the same name as {other}")

    def check_agreement(self, ids):
        authors = {str(common.read_toml(self.submission / "plugins" / i / "entry.toml")[0].get("author", ""))
                   .lower() for i in ids if (self.submission / "plugins" / i).is_dir()}
        # usrutils is the account of this repository, so its maintainers agree for it themselves.
        is_for_others = self.is_maintainer and authors - {self.author.lower(), "usrutils"}
        if is_for_others:
            texts = [self.body or "", *(message for _, message in self.commits)]
            if not any(ISSUE.search(text) for text in texts):
                self.add("error", "terms", "plugins", "is sent for somebody else. Link to the issue where the "
                                                      "author agreed to the terms")
        elif authors:
            template = (self.base / TEMPLATE).read_text(encoding="utf-8")
            for message in check_boxes(self.body, template):
                self.add("error", "terms", "plugins", message)
        for commit, message in self.commits:
            if not SIGNED.search(message):
                self.add("error", "sign-off", "plugins", f"commit {commit[:10]} has no Signed-off-by line. "
                                                         "git commit -s writes it")


def read_commits(data):
    """Of `git log --format=%H%x00%B%x00 -z`-like text: hash and message in turns."""
    parts = data.decode("utf-8", "replace").split("\0")
    return [(commit.strip(), message) for commit, message in zip(parts[::2], parts[1::2])]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", type=Path, default=common.HERE)
    parser.add_argument("--submission", type=Path, required=True)
    parser.add_argument("--changes", type=Path, required=True)
    parser.add_argument("--commits", type=Path, required=True)
    parser.add_argument("--event", type=Path, required=True, help="the file in GITHUB_EVENT_PATH")
    results.add_options(parser)
    options = parser.parse_args()
    sent = json.loads(options.event.read_text(encoding="utf-8"))["pull_request"]
    request = PullRequest(options.base, options.submission, read_changes(options.changes.read_bytes()),
                          sent["user"]["login"], sent["body"], read_commits(options.commits.read_bytes()))
    return results.report("Rules", request.run(), options)


if __name__ == "__main__":
    sys.exit(main())
