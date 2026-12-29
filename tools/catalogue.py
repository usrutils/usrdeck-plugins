#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Writes PLUGINS.md, REMOVED.md and index.json from the entries.

python3 tools/catalogue.py               writes them
python3 tools/catalogue.py --check       fails when they are not up to date
python3 tools/catalogue.py --digest ID   prints what reviews.toml needs for a review

index.json is for usrdeck, see docs/index.md. It names a commit, so commit your plugin first.
"""

import argparse
import datetime
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import licenses  # noqa: E402
from common import markdown as md  # noqa: E402

HEAD = """<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT

A script writes this file at each merge. Do not edit it: tools/catalogue.py
-->

"""
FORMAT = 1
WHY_REMOVED = {"harmful": "It was harmful", "rights": "Somebody else has rights to it", "broken": "It did not work",
               "author": "The author asked for it"}


def mark(name, text):
    return f'<img src="assets/marks/{name}.svg" alt="" width="14" height="14"> {text}'


def look_up(entry, digest, reviews, problems):
    """The problem and the review of an entry, or None. Both count only for exactly the files that
    somebody looked at."""
    problem = next((p for p in problems if (p.get("id"), p.get("digest")) == (entry["id"], digest)), None)
    review = next((r for r in reviews if (r.get("id"), r.get("version"), r.get("digest")) ==
                   (entry["id"], entry["version"], digest)), None)
    return problem, review


def approval_of(entry, digest, settings):
    """The approval of the owner for exactly these files, or None. It is not a review."""
    one = next((a for a in settings.get("approvals", []) if (a.get("id"), a.get("version"), a.get("digest")) ==
                (entry["id"], entry["version"], digest)), None)
    if one is None:
        return None
    tested = one.get("tested")
    if one.get("by") not in settings.get("maintainers", []):
        raise SystemExit(f"reviews.toml: only a maintainer can approve {entry['id']}")
    if not tested or not isinstance(tested, list) or set(tested) - set(entry.get("tested", [])):
        raise SystemExit(f"reviews.toml: tested of the approval for {entry['id']} has to be systems that are in tested "
                         "of its entry.toml")
    return one


def state(entry, digest, settings, problems):
    problem, review = look_up(entry, digest, settings.get("reviews", []), problems)
    if problem:
        return mark("problem", "**Problem found. Do not install it for now**")
    marks = []
    if review:
        marks.append(mark("reviewed", f"Reviewed at version {md(entry['version'])}"))
    if approval := approval_of(entry, digest, settings):
        systems = " and ".join(label for key, label in common.PLATFORMS.items() if key in approval["tested"])
        marks.append(mark("approved", f"Approved by usrutils at version {md(entry['version'])}, tested on {systems}"))
    return "<br>".join(marks) or mark("listed", "Listed")


def artwork(entry):
    lines = []
    for one in entry.get("artwork", []):
        name = one["license"]
        notes = [text for test, text in (
            (licenses.is_noncommercial, "not for commercial use"),
            (licenses.forbids_changes, "no changed versions"),
            (licenses.is_share_alike, "same license for changed versions"),
        ) if test(name)]
        line = f"Artwork: {md(name)}"
        if one.get("license_url"):
            line = f"Artwork: [{md(name)}]({one['license_url']})"
        if one.get("author"):
            who = f"[{md(one['author'])}]({one['source']})" if one.get("source") else md(one["author"])
            line += f" by {who}"
        if "changed" in one:
            how = f": {md(one['changes'])}" if one.get("changes") else ""
            line += f", changed{how}" if one["changed"] else ", not changed"
        lines.append(line + (f" ({', '.join(notes)})" if notes else ""))
    return lines


def row(entry, digest, settings, problems):
    name, kind = entry["id"], entry["kind"]
    linked, is_included = kind in common.LINKED, kind == "included"
    title = f"**[{md(entry['name'])}](plugins/{name})**" + ("" if is_included else f" {md(entry['version'])}")
    lines = [f"{title} by [{md(entry['author'])}](https://github.com/{entry['author']})", md(entry["description"])]
    systems = [label + (" (tested)" if key in entry.get("tested", []) else "")
               for key, label in common.PLATFORMS.items() if key in entry["platforms"]]
    about = [common.KINDS[kind][0], ", ".join(systems), f"usrdeck {md(entry['usrdeck'])} or newer"]
    if entry.get("license"):
        about.append(md(entry["license"]))
    lines.append(" · ".join(about))
    lines += artwork(entry)
    if entry.get("needs"):
        lines.append("Needs " + ", ".join(md(n) for n in entry["needs"]))
    if entry.get("account"):
        lines.append(md(entry["account"]))
    if kind in ("native", *common.LINKED):
        lines.append("Runs with all rights of your user")
    for one in entry.get("permissions", []):
        what = common.PERMISSIONS.get(one["name"])
        if one["name"].startswith("network:"):
            what = "talks to this server"
        elif one["name"].startswith("plugin:"):
            what = "uses this plugin"
        lines.append(f"Wants `{one['name']}`, {what}: {md(one['why'])}")
    for one in entry.get("hosts", []):
        where = "any server" if one["name"] == "*" else f"`{one['name']}`"
        lines.append(f"Uses {where}: {md(one['why'])}")
    if linked:
        link = entry["linked"]
        lines.append(mark("compiled", "Compiled, not built by us" if kind == "compiled" else
                          "Made for another app, not in this repository"))
        lines.append(f"[File]({link['file']}) with SHA-256 `{link['sha256']}`, "
                     f"[source]({link['source']}/tree/{link['commit']})")
    if is_included:
        lines.append(f"[Guide]({entry['homepage']}), [source]({entry['source']})")
        lines.append(mark("included", "Comes with usrdeck, nothing to install"))
        # Nobody reviews it here, but a warning has to be seen.
        if look_up(entry, digest, [], problems)[0]:
            lines.append(mark("problem", "**Problem found. Do not use it for now**"))
    else:
        lines.append(state(entry, digest, settings, problems))
    picture = f'<img src="plugins/{name}/{entry["preview"]}" alt="" width="300">'
    return f"| {picture} | {'<br>'.join(lines)} |"


def read_all(root):
    """Entries that are not hidden, what is in reviews.toml, and problems."""
    entries = common.load_all(root)
    settings = common.read_toml(root / "reviews.toml", common.MIB)[0]
    problems = common.read_toml(root / "problems.toml", common.MIB)[0].get("problems", [])
    # Out of sight while somebody looks at it, for example at a question about rights.
    for one in problems:
        if one.get("hide") is True:
            entries.pop(one.get("id"), None)
    return entries, settings, problems


def plugins_page(root):
    entries, settings, problems = read_all(root)
    included = [e for e in entries.values() if e["kind"] == "included"]
    others = [e for e in entries.values() if e["kind"] != "included"]
    count = len(others)

    def table(some):
        some = sorted(some, key=lambda e: e["name"].lower())
        return ["| | |", "|---|---|",
                *(row(e, common.digest(root / "plugins" / e["id"], e), settings, problems) for e in some), ""]

    lines = [HEAD + "# Plugins", "",
             "What the marks mean, how to install something, and what to look out for is in the "
             "[README](README.md). Everything in here comes from its author, and usrutils gives no guarantee for it.",
             ""]
    if not others:
        lines += ["There is nothing in here yet.", ""]
    else:
        lines += [f"{count} {'entry' if count == 1 else 'entries'} so far."
                  + (" What usrdeck brings itself is [at the end](#comes-with-usrdeck)." if included else ""), ""]
    for key, title in common.CATEGORIES.items():
        if some := [e for e in others if e["category"] == key]:
            lines += [f"## {title}", "", *table(some)]
    if included:
        lines += ["## Comes with usrdeck", "",
                  "These plugins are a part of usrdeck and made by usrutils. There is nothing to install, and you find "
                  "their actions in the editor. If you have removed one, `usrdeckctl plugin add ID` puts it back "
                  "without a download, for example with `weather` as the ID.", "", *table(included)]
    return "\n".join(lines)


def removed_page(root):
    removed = common.read_toml(root / "removed.toml", common.MIB)[0].get("removed", [])
    lines = [HEAD + "# Removed", "",
             "These were in the collection and are not any more. If you have one of them, the last column says "
             "what to do.", ""]
    if not removed:
        lines += ["Nothing was removed so far.", ""]
    else:
        lines += ["| Plugin | Versions | Removed on | Why | What to do |", "|---|---|---|---|---|"]
        for one in sorted(removed, key=lambda r: str(r["date"]), reverse=True):
            why = WHY_REMOVED[one["why"]] + (f". {md(one['what'], 500)}" if one.get("what") else "")
            lines.append(f"| **{md(one['name'])}** ({md(one['id'])}) | {md(one['versions'])} | {md(one['date'])} | "
                         f"{why} | {md(one['todo'], 500)} |")
        lines.append("")
    return "\n".join(lines)


def git(root, *arguments):
    return subprocess.run(["git", *arguments], cwd=root, capture_output=True, check=True).stdout


def commit_of_plugins(root):
    """The last commit on main that changed plugins/, and its time. The index comes in a later commit,
    so it cannot name its own, and this one stays the same as long as no plugin changes."""
    commit = git(root, "log", "-1", "--first-parent", "--format=%H", "--", "plugins").decode().strip()
    commit = commit or git(root, "rev-parse", "HEAD").decode().strip()
    is_whole = git(root, "rev-parse", "--is-shallow-repository").strip() == b"false"
    if not is_whole or git(root, "ls-tree", "HEAD", "plugins") != git(root, "ls-tree", commit, "plugins"):
        raise SystemExit("The history is not complete. git fetch --unshallow gets all of it")
    seconds = int(git(root, "log", "-1", "--format=%ct", commit))
    return commit, datetime.datetime.fromtimestamp(seconds, datetime.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def files_at(root, commit):
    """Every file in plugins/ as people get it from this commit, by path."""
    result = {}
    for line in git(root, "ls-tree", "-r", "-z", commit, "--", "plugins").decode().split("\0"):
        if line:
            about, path = line.split("\t", 1)
            mode, _, blob = about.split()
            data = git(root, "cat-file", "blob", blob)
            result[path] = {"path": path, "size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            if mode == "100755":
                result[path]["executable"] = True
    return result


def index_page(root, commit, date, files):
    """What usrdeck reads. docs/index.md describes it, so change both, and FORMAT when an old usrdeck
    would get it wrong."""
    entries, settings, problems = read_all(root)
    plugins = []
    for name, entry in sorted(entries.items()):
        folder = common.payload_name(entry)
        base = f"plugins/{name}/{folder}/" if folder else None
        preview = files.get(f"plugins/{name}/{entry['preview']}")
        inside = [file for path, file in sorted(files.items()) if base and path.startswith(base)]
        if preview is None or bool(folder) != bool(inside):
            raise SystemExit(f"plugins/{name} is not in the commit {commit[:10]}. Commit it first")
        digest = common.digest(root / "plugins" / name, entry)
        problem, review = look_up(entry, digest, settings.get("reviews", []), problems)
        approval = approval_of(entry, digest, settings)
        one = {key: entry[key] for key in ("id", "name", "kind", "author", "version", "description", "category",
                                           "usrdeck")}
        one |= {key: entry.get(key) for key in ("license", "homepage", "source", "account")}
        one |= {key: entry.get(key, []) for key in ("tags", "platforms", "tested", "needs", "permissions", "hosts",
                                                    "parts")}
        one["artwork"] = [{key: art.get(key) for key in ("license", "files", "author", "source", "license_url",
                                                         "changed", "changes")}
                          | {"noncommercial": licenses.is_noncommercial(art["license"]),
                             "no_changes": licenses.forbids_changes(art["license"]),
                             "share_alike": licenses.is_share_alike(art["license"])}
                          for art in entry.get("artwork", [])]
        one["page"] = f"https://github.com/{common.REPOSITORY}/tree/main/plugins/{name}"
        one["reviewed"] = {"version": entry["version"], "date": str(review.get("date", ""))} if review else None
        one["approved"] = {"version": entry["version"], "date": str(approval.get("date", "")),
                           "tested": approval["tested"]} if approval else None
        one["problem"] = {key: str(problem.get(key, "")) for key in ("since", "text")} if problem else None
        one |= {"preview": preview, "folder": folder, "base": base, "files": inside, "linked": entry.get("linked")}
        plugins.append(one)
    removed = common.read_toml(root / "removed.toml", common.MIB)[0].get("removed", [])
    return json.dumps({
        "format": FORMAT,
        "note": "Written by tools/catalogue.py at each merge. Do not edit it. docs/index.md describes it",
        "name": "usrdeck-plugins",
        "homepage": f"https://github.com/{common.REPOSITORY}",
        "commit": commit,
        "date": date,
        "files": f"https://raw.githubusercontent.com/{common.REPOSITORY}/{commit}/",
        "categories": [{"id": key, "name": title} for key, title in common.CATEGORIES.items()],
        "plugins": plugins,
        "removed": [{key: str(one.get(key, "")) for key in ("id", "name", "versions", "date", "why", "what", "todo")}
                    for one in removed],
    }, indent=1, ensure_ascii=False) + "\n"


def pages(root):
    commit, date = commit_of_plugins(root)
    return {"PLUGINS.md": plugins_page(root), "REMOVED.md": removed_page(root),
            "index.json": index_page(root, commit, date, files_at(root, commit))}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=common.HERE, type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--digest", metavar="ID")
    options = parser.parse_args()
    if options.digest:
        entry = common.load_all(options.root).get(options.digest) or sys.exit("There is no such plugin")
        print(common.digest(options.root / "plugins" / options.digest, entry))
        return 0
    is_same = True
    for name, text in pages(options.root).items():
        path = options.root / name
        if path.exists() and path.read_text(encoding="utf-8") == text:
            continue
        is_same = False
        if options.check:
            print(f"{name} is not what tools/catalogue.py writes")
        else:
            path.write_text(text, encoding="utf-8")
            print(f"Wrote {name}")
    return 1 if options.check and not is_same else 0


if __name__ == "__main__":
    sys.exit(main())
