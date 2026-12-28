# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Shows findings in the terminal and in the summary of a GitHub job."""

import json
from pathlib import Path

from common import ID, clean, markdown

MOST = 200


def add_options(parser):
    parser.add_argument("--summary", type=Path, help="add the result to this file, as Markdown")
    parser.add_argument("--problems", type=Path, help="write the ids with errors into this file")
    parser.add_argument("--brief", action="store_true",
                        help="only say which plugin and which rule, without the place")


def plugin_of(finding):
    parts = finding.path.split("/")
    return parts[1] if len(parts) > 1 and parts[0] == "plugins" and ID.fullmatch(parts[1]) else ""


def report(title, findings, options, what=""):
    """Prints everything and gives the exit code. All texts can come from strangers."""
    findings = sorted(set(findings), key=lambda f: (f.level != "error", f.path, f.line, f.rule))
    if options.brief:
        findings = [f for f in findings if f.level == "error"]
        rows = sorted({(f.level, plugin_of(f) or "?", f.rule, "") for f in findings})
    else:
        rows = []
        for f in findings:
            place = f.path + (f":{f.line}" if f.line else "")
            rows.append((f.level, place, f.rule, f.message + (f" ({clean(f.excerpt, 60)})" if f.excerpt else "")))
    errors = sum(f.level == "error" for f in findings)
    end = f"{errors} to fix, {len(findings) - errors} for a person to look at"
    end = f"{what}: {end}" if what else end
    for level, place, rule, message in rows[:MOST]:
        print(f"{level:5}  {clean(place)}  {clean(message, 400)}  [{clean(rule)}]")
    if len(rows) > MOST:
        print(f"and {len(rows) - MOST} more")
    print(end)
    if options.summary:
        lines = [f"### {title}", "", end + ".", ""]
        if rows:
            lines += ["| | Where | What | Rule |", "|---|---|---|---|"]
            for level, place, rule, message in rows[:MOST]:
                sign = "**Fix**" if level == "error" else "Look"
                lines.append(f"| {sign} | {markdown(place)} | {markdown(message, 400)} | {markdown(rule)} |")
            if len(rows) > MOST:
                lines += ["", f"And {len(rows) - MOST} more."]
        with open(options.summary, "a", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n\n")
    if options.problems:
        some = sorted({(plugin_of(f), f.rule) for f in findings
                       if f.level == "error" and plugin_of(f) and f.rule != "unreachable"})
        options.problems.write_text(json.dumps([{"id": i, "rule": r} for i, r in some]), encoding="utf-8")
    return 1 if errors else 0
