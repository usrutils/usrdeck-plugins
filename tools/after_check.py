#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Labels and one comment after the check of a pull request, and a warning after the weekly scan.

This is the only script that may write, so it never sees files of a pull request on the disk. It
asks GitHub for the names of the files and for entry.toml, and takes both only as text.

python3 tools/after_check.py pull-request
python3 tools/after_check.py collection FOLDER
python3 tools/after_check.py merged
"""

import datetime
import json
import os
import re
import sys
import time
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogue  # noqa: E402
import common  # noqa: E402
import github  # noqa: E402
import licenses  # noqa: E402
import pull_request  # noqa: E402
from common import markdown  # noqa: E402
from github import PLACE, api  # noqa: E402

BOT = "github-actions[bot]"
MARK = "<!-- usrdeck-plugins: check -->"
WEEKLY = "<!-- usrdeck-plugins: weekly scan -->"
# The names of the jobs in check.yml. Others are not shown, because a pull request can invent them.
JOBS = {"Rules": "Rules, licenses and permissions", "Scans": "Viruses, secrets and known holes",
        "Code": "Code analysis", "Linked files": "Linked files"}
WORDS = {"success": "No errors", "failure": "**Something to fix**", "cancelled": "Did not finish",
         "timed_out": "Did not finish", "skipped": "Not needed"}
# Labels that this script sets and takes away. People set all others.
OURS = ("type: ", "care: ", "license: ", "kind: ", "category: ", "platform: ", "state: ", "priority: ")
LOW_PRIORITIES = {"priority: 4 update", "priority: 5 new"}


def labels_for(ids, others, entries, listed, is_good, current, is_same_commit):
    """The labels that a pull request should have."""
    new = set()
    if others:
        new.add("care: repository files")
    if not ids:
        new.add("type: repository")
    for name in ids:
        entry = entries.get(name)
        if entry is None:
            new.add("type: removal")
            continue
        new.add("type: update" if name in listed else "type: submission")
        for family, value, known in (("kind", entry.get("kind"), common.KINDS),
                                     ("category", entry.get("category"), common.CATEGORIES)):
            if isinstance(value, str) and value in known:
                new.add(f"{family}: {value}")
        platforms = entry.get("platforms")
        new |= {f"platform: {p}" for p in common.PLATFORMS if isinstance(platforms, list) and p in platforms}
        wants = set(map(str, common.permission_names(entry)))
        new |= {f"care: {p}" for p in ("commands", "profiles") if p in wants}
        if common.host_names(entry):
            new.add("care: network")
        if entry.get("kind") in ("native", *common.LINKED):
            new.add("care: native")
        new.add("license: ok" if has_good_license(entry) else "license: problem")
    kept = {n for n in current if n.startswith("priority: ") and n not in LOW_PRIORITIES}
    if kept:
        new |= kept
    elif "type: submission" in new:
        new.add("priority: 5 new")
    elif "type: update" in new:
        new.add("priority: 4 update")
    if is_same_commit and "state: approved" in current and is_good:
        new.add("state: approved")
    else:
        # Somebody approved other files than these.
        new.add("state: needs review" if is_good else "state: changes wanted")
    return new | {n for n in current if not n.startswith(OURS)}


def has_good_license(entry):
    art = entry.get("artwork") if isinstance(entry.get("artwork"), list) else []
    try:
        if entry.get("license"):
            licenses.check_code(entry["license"])
        for one in art:
            licenses.check_artwork(one["license"])
    except (licenses.LicenseError, KeyError, TypeError):
        return False
    return bool(entry.get("license") or art)


def comment_for(commit, jobs, run, notes, touches_checks):
    lines = [MARK, f"<!-- commit: {commit} -->", "", "### Checks", "", "| | |", "|---|---|"]
    lines += [f"| {title} | {WORDS.get(jobs.get(name), 'Did not run')} |" for name, title in JOBS.items()]
    lines += ["", f"[The summary](https://github.com/{common.REPOSITORY}/actions/runs/{run}) says what to fix and "
                  "what a person has to look at. After a new push it runs again."]
    if notes:
        lines += ["", "**Different from the version before:**", ""]
        lines += [f"- {markdown(note)}" for note in notes[:12]]
        if len(notes) > 12:
            lines.append(f"- and {len(notes) - 12} more")
    if touches_checks:
        lines += ["", "**This changes the workflows or scripts of the repository, so the results above could have been "
                      "changed too.** The owner has to look at it first."]
    lines += ["", "The checks find known signs and prove nothing. A person decides, and nothing is merged automatically."]
    return "\n".join(lines)


def commit_in(comment):
    match = re.search(rf"^<!-- commit: ({common.COMMIT.pattern}) -->$", comment.replace("\r", ""), re.M)
    return match[1] if match else None


def read_entry(name, commit):
    """None when the folder is deleted, {} when it cannot be read."""
    try:
        data = api(f"{PLACE}/contents/plugins/{name}/entry.toml?ref={commit}", raw=True)
    except github.Missing:
        return None
    try:
        return tomllib.loads(data.decode("utf-8")) if len(data) <= common.MAX_ENTRY else {}
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, RecursionError):
        return {}


def after_pull_request(run):
    commit, source = run["head_sha"], (run.get("head_repository") or {}).get("full_name")
    if run["conclusion"] not in ("success", "failure", "timed_out"):
        return print("The check did not run")
    pulls = [p for p in api(f"{PLACE}/pulls?state=open&base=main&per_page=100", pages=True)
             if p["head"]["sha"] == commit and (p["head"]["repo"] or {}).get("full_name") == source]
    if len(pulls) != 1:
        return print("There is no open pull request with this commit")
    number = int(pulls[0]["number"])
    files = api(f"{PLACE}/pulls/{number}/files?per_page=100", pages=True)
    paths = [f["filename"] for f in files] + [f["previous_filename"] for f in files if f.get("previous_filename")]
    ids, others = pull_request.sort_paths(paths)
    if len(files) >= 3000:
        others.append("more files than GitHub lists")
    ids = [name for name in ids if common.ID.fullmatch(name)][:20]
    listed = common.load_all(common.HERE)
    entries = {name: read_entry(name, commit) for name in ids}
    notes = []
    for name, entry in entries.items():
        if entry and name in listed:
            try:
                notes += pull_request.compare(listed[name], entry)
            except (TypeError, AttributeError):
                notes.append(f"{name}: the entry has the wrong form")

    comments = [c for c in api(f"{PLACE}/issues/{number}/comments?per_page=100", pages=True)
                if c["user"]["login"] == BOT and c["body"].startswith(MARK)]
    before = commit_in(comments[0]["body"]) if comments else None
    current = {label["name"] for label in pulls[0]["labels"]}
    is_good = run["conclusion"] == "success"
    wanted = labels_for(ids, others, entries, listed, is_good, current, before == commit)
    if wanted != current:
        api(f"{PLACE}/issues/{number}/labels", "PUT", {"labels": sorted(wanted)})
    jobs = {j["name"]: j["conclusion"] for j in
            api(f"{PLACE}/actions/runs/{int(run['id'])}/jobs?per_page=100")["jobs"]}
    body = comment_for(commit, jobs, int(run["id"]), notes,
                       any(path.startswith((".github/", "tools/")) for path in others))
    if comments:
        api(f"{PLACE}/issues/comments/{int(comments[0]['id'])}", "PATCH", {"body": body})
    else:
        api(f"{PLACE}/issues/{number}/comments", "POST", {"body": body})
    return print(f"Labels and comment are on pull request {number}")


def after_merge(event, wait=time.sleep):
    """A merge is the yes of a person, so the pull request gets the label for that."""
    commit = event["after"]
    if not common.COMMIT.fullmatch(commit):
        return print("There is no commit")
    for seconds in (0, 5, 15):
        # GitHub needs a moment to know which pull request a new commit belongs to.
        wait(seconds)
        pulls = [p for p in api(f"{PLACE}/commits/{commit}/pulls") if p["merged_at"] and p["base"]["ref"] == "main"]
        if pulls:
            break
    for pull in pulls:
        current = {label["name"] for label in pull["labels"]}
        wanted = {name for name in current if not name.startswith("state: ")} | {"state: approved"}
        if wanted != current:
            api(f"{PLACE}/issues/{int(pull['number'])}/labels", "PUT", {"labels": sorted(wanted)})
        print(f"Pull request {int(pull['number'])} is approved")
    return None if pulls else print("No pull request belongs to this")


def read_problems(folder, listed):
    """The ids that a scan has something against. Only names that are in the collection."""
    names = set()
    for path in sorted(folder.rglob("problems-*.json"))[:50] if folder.is_dir() else []:
        if path.is_file() and path.stat().st_size <= common.MIB:
            some = json.loads(path.read_text(encoding="utf-8"))
            names |= {str(one.get("id")) for one in some if isinstance(one, dict)} if isinstance(some, list) else set()
    return sorted(name for name in names if name in listed and common.ID.fullmatch(name))


def add_warnings(names, listed, root):
    """Puts entries into problems.toml, which the catalogue shows. Gives the new ones."""
    path = root / "problems.toml"
    known = {(p.get("id"), p.get("digest")) for p in common.read_toml(path, common.MIB)[0].get("problems", [])}
    new = []
    for name in names:
        digest = common.digest(root / "plugins" / name, listed[name])
        if (name, digest) not in known:
            new.append(name)
            with open(path, "a", encoding="utf-8") as file:
                file.write(f'\n[[problems]]\nid = "{name}"\ndigest = "{digest}"\n'
                           f'since = "{datetime.date.today().isoformat()}"\n'
                           'text = "The weekly scan has found something. It can be a false alarm."\n')
    return new


def after_collection(run, path):
    listed = common.load_all(common.HERE)
    names = read_problems(path, listed)
    is_good = run["conclusion"] == "success"
    if is_good and not names:
        return print("The weekly scan found nothing")
    address = f"https://github.com/{common.REPOSITORY}/actions/runs/{int(run['id'])}"
    if names:
        what = "The weekly scan has found something in these entries:\n\n" + "\n".join(f"- {n}" for n in names) + \
               "\n\nThe catalogue says not to install them until somebody has looked at it. It can be a false alarm. " \
               "Please do not write details about a hole here."
    else:
        what = "The weekly scan did not finish, so nobody knows whether everything is fine. Please run it again."
    body = f"{WEEKLY}\n{what}\n\n[The run]({address}), {datetime.date.today().isoformat()}"
    issues = [i for i in api(f"{PLACE}/issues?state=open&per_page=100&creator=github-actions%5Bbot%5D", pages=True)
              if "pull_request" not in i and (i["body"] or "").startswith(WEEKLY)]
    if issues:
        api(f"{PLACE}/issues/{int(issues[0]['number'])}", "PATCH", {"body": body})
    else:
        api(f"{PLACE}/issues", "POST", {"title": "The weekly scan needs a look", "body": body,
                                        "labels": ["priority: 1 harmful", "type: problem"]})
    if add_warnings(names, listed, common.HERE):
        for name, text in catalogue.pages(common.HERE).items():
            (common.HERE / name).write_text(text, encoding="utf-8")
        github.commit("docs: warn about entries that the weekly scan found", ["PLUGINS.md", "index.json", "problems.toml"])
    return print("The issue is up to date")


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    if sys.argv[1:] == ["merged"]:
        after_merge(event)
    elif sys.argv[1:] == ["pull-request"]:
        after_pull_request(event["workflow_run"])
    elif len(sys.argv) == 3 and sys.argv[1] == "collection":
        after_collection(event["workflow_run"], Path(sys.argv[2]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
