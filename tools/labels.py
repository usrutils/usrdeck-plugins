#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Writes the labels of .github/labels.toml to GitHub, through `gh`.

python3 tools/labels.py           only says what it would do
python3 tools/labels.py --apply   does it

It never deletes a label. It lists the ones that are not in the file.
"""

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

FILE = common.HERE / ".github" / "labels.toml"


def wanted():
    data, problem = common.read_toml(FILE)
    if problem:
        sys.exit(f"labels.toml {problem}")
    return [{"name": f"{family['family']}: {one['name']}", "color": one.get("color", family.get("color")),
             "description": one["text"], "was": one.get("was")}
            for family in data["labels"] for one in family["labels"]]


def plan(wanted_ones, current):
    """What to do as (what, old name, new values), and the names that are not in the file."""
    by_name = {c["name"].lower(): c for c in current}
    steps, known = [], set()
    for one in wanted_ones:
        new = {key: one[key] for key in ("name", "color", "description")}
        old = by_name.get(one["name"].lower())
        known.add(one["name"].lower())
        if old is None and one["was"] and one["was"].lower() in by_name:
            known.add(one["was"].lower())
            steps.append(("rename", by_name[one["was"].lower()]["name"], new))
        elif old is None:
            steps.append(("create", None, new))
        elif any((old.get(k) or "") != new[k] for k in new):
            steps.append(("change", old["name"], new))
    return steps, sorted(c["name"] for c in current if c["name"].lower() not in known)


def gh(*arguments, data=None):
    done = subprocess.run(["gh", "api", *arguments, *(["--input", "-"] if data else [])], check=False,
                          input=json.dumps(data) if data else None, capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"gh: {done.stderr.strip()}")
    return done.stdout


def main():
    is_real = "--apply" in sys.argv[1:]
    place = f"repos/{common.REPOSITORY}/labels"
    current = [label for page in json.loads(gh(f"{place}?per_page=100", "--paginate", "--slurp")) for label in page]
    steps, others = plan(wanted(), current)
    for what, old, new in steps:
        print(f"{what} {old + ' to ' if what == 'rename' else ''}{new['name']} #{new['color']}")
        if is_real and what == "create":
            gh(place, "--method", "POST", data=new)
        elif is_real:
            gh(f"{place}/{quote(old, safe='')}", "--method", "PATCH",
               data={"new_name": new["name"], "color": new["color"], "description": new["description"]})
    print(f"{len(steps)} {'done' if is_real else 'to do, run it with --apply'}")
    if others:
        print(f"Not in the file and left alone: {', '.join(others)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
