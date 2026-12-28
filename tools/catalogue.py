#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Writes PLUGINS.md and REMOVED.md from the entries.

python3 tools/catalogue.py               writes them
python3 tools/catalogue.py --check       fails when they are not up to date
python3 tools/catalogue.py --digest ID   prints what reviews.toml needs for a review
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import licenses  # noqa: E402
from common import markdown as md  # noqa: E402

HEAD = """<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT

A script writes this file after each merge. Do not edit it: tools/catalogue.py
-->

"""
WHY_REMOVED = {"harmful": "It was harmful", "rights": "Somebody else has rights to it", "broken": "It did not work",
               "author": "The author asked for it"}


def mark(name, text):
    return f'<img src="assets/marks/{name}.svg" alt="" width="14" height="14"> {text}'


def state(entry, digest, reviews, problems):
    """Problems and reviews count only for exactly the files that somebody looked at."""
    name = entry["id"]
    if any(p.get("id") == name and p.get("digest") == digest for p in problems):
        return mark("problem", "**Problem found. Do not install it for now**")
    for one in reviews:
        if (one.get("id"), one.get("version"), one.get("digest")) == (name, entry["version"], digest):
            return mark("reviewed", f"Reviewed at version {md(entry['version'])}")
    return mark("listed", "Listed")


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


def row(entry, digest, reviews, problems):
    name, kind = entry["id"], entry["kind"]
    linked = kind in common.LINKED
    title = f"**[{md(entry['name'])}](plugins/{name})** {md(entry['version'])}"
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
        lines.append(f"Uses `{one['name']}`: {md(one['why'])}")
    if linked:
        link = entry["linked"]
        lines.append(mark("compiled", "Compiled, not built by us" if kind == "compiled" else
                          "Made for another app, not in this repository"))
        lines.append(f"[File]({link['file']}) with SHA-256 `{link['sha256']}`, "
                     f"[source]({link['source']}/tree/{link['commit']})")
    lines.append(state(entry, digest, reviews, problems))
    picture = f'<img src="plugins/{name}/{entry["preview"]}" alt="" width="300">'
    return f"| {picture} | {'<br>'.join(lines)} |"


def plugins_page(root):
    entries = common.load_all(root)
    reviews = common.read_toml(root / "reviews.toml", common.MIB)[0].get("reviews", [])
    problems = common.read_toml(root / "problems.toml", common.MIB)[0].get("problems", [])
    # Out of sight while somebody looks at it, for example at a question about rights.
    for one in problems:
        if one.get("hide") is True:
            entries.pop(one.get("id"), None)
    count = len(entries)
    lines = [HEAD + "# Plugins", "",
             "What the marks mean, how to install something, and what to look out for is in the "
             "[README](README.md). Everything in here comes from its author, and usrutils gives no guarantee for it.",
             ""]
    if not entries:
        lines += ["There is nothing in here yet.", ""]
    else:
        lines += [f"{count} {'entry' if count == 1 else 'entries'} so far.", ""]
    for key, title in common.CATEGORIES.items():
        some = sorted((e for e in entries.values() if e["category"] == key), key=lambda e: e["name"].lower())
        if some:
            lines += [f"## {title}", "", "| | |", "|---|---|"]
            lines += [row(e, common.digest(root / "plugins" / e["id"], e), reviews, problems) for e in some]
            lines.append("")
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
    for name, page in (("PLUGINS.md", plugins_page), ("REMOVED.md", removed_page)):
        path, text = options.root / name, page(options.root)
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
