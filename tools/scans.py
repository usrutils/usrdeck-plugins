#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Reads what other scanners wrote and shows it like our own findings.

python3 tools/scans.py clamav|gitleaks|osv|bandit|codeql FILE [--root FOLDER] [--code NUMBER]

The files come from programs that looked at files of strangers, so nothing in them is trusted.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import pull_request  # noqa: E402
import results  # noqa: E402
from common import Finding  # noqa: E402

TITLES = {"clamav": "Viruses (ClamAV)", "gitleaks": "Secrets (Gitleaks)", "osv": "Known holes (OSV)",
          "bandit": "Python code (Bandit)", "codeql": "JavaScript code (CodeQL)"}


def short(path, root):
    """The path from plugins/ on. Files that were linked are called ID.data."""
    path = str(path).removeprefix("./")
    for start in (str(Path(root).resolve()) + "/", str(root).rstrip("/") + "/"):
        path = path.removeprefix(start)
    if "/" not in path and path.endswith(".data"):
        return f"plugins/{path.removesuffix('.data')}/entry.toml"
    return path


def clamav(text, root):
    for line in text.splitlines():
        if line.endswith(" FOUND"):
            path, _, name = line.removesuffix(" FOUND").rpartition(": ")
            yield Finding("error", "virus", short(path, root), 0, f"ClamAV knows this as {name}")


def gitleaks(text, root):
    for one in json.loads(text or "[]") or []:
        # Without the text that was found, although it is already covered with REDACTED.
        yield Finding("error", "secret", short(one["File"], root), int(one.get("StartLine", 0)),
                      f"looks like a password, key or token ({one.get('RuleID')}). Take it out and make a new one")


def osv(text, root):
    for source in json.loads(text or "{}").get("results") or []:
        path = short(source["source"]["path"], root)
        for package in source.get("packages") or []:
            about = package["package"]
            names = sorted({v["id"] for v in package.get("vulnerabilities") or []})
            yield Finding("error", "dependency", path, 0, f"{about['name']} {about.get('version')} has known holes: "
                                                          f"{', '.join(names[:5])}. Use a newer version")


def bandit(text, root):
    data = json.loads(text)
    for one in data["results"]:
        yield Finding("look", f"bandit {one['test_id']}", short(one["filename"], root), int(one["line_number"]),
                      one["issue_text"])
    for one in data.get("errors") or []:
        yield Finding("look", "bandit", short(one["filename"], root), 0, "Bandit cannot read this file")


def codeql(text, root):
    for run in json.loads(text)["runs"]:
        for one in run.get("results") or []:
            place = one["locations"][0]["physicalLocation"]
            yield Finding("look", f"codeql {one['ruleId']}", "plugins/" + place["artifactLocation"]["uri"],
                          int(place.get("region", {}).get("startLine", 0)), one["message"]["text"])


# What the program returns when it worked, with or without findings.
GOOD_CODES = {"clamav": (0, 1), "gitleaks": (0,), "osv": (0, 1, 128), "bandit": (0,), "codeql": (0,)}


def read(tool, path, root, code):
    if code not in GOOD_CODES[tool]:
        raise ValueError(f"it ended with code {code}")
    text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
    if tool == "osv" and code == 128:
        return []  # There are no lock files
    findings = list({"clamav": clamav, "gitleaks": gitleaks, "osv": osv, "bandit": bandit, "codeql": codeql}
                    [tool](text, root))
    if code == 1 and not findings:
        raise ValueError("it found something, but nobody can read what")
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tool", choices=TITLES)
    parser.add_argument("file", type=Path)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--code", type=int, default=0, help="what the scanner returned")
    parser.add_argument("--changes", type=Path, help="leave out plugins that a pull request does not change")
    results.add_options(parser)
    options = parser.parse_args()
    try:
        findings = read(options.tool, options.file, options.root, options.code)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        # A scan that did not work is never a good result.
        findings = [Finding("error", "scan", options.tool, 0, f"the scan did not work: {error}")]
    if options.changes:
        changed, _ = pull_request.sort_paths(
            path for _, path in pull_request.read_changes(options.changes.read_bytes()))
        findings = [f for f in findings if results.plugin_of(f) in ("", *changed)]
    return results.report(TITLES[options.tool], findings, options)


if __name__ == "__main__":
    sys.exit(main())
