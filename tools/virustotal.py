#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Asks VirusTotal what it knows about the checksum of a linked file. Uploads nothing.

A maintainer starts it by hand with the number of a pull request in NUMBER. Only the checksum of
the entry gets near the key, and only after it was checked to be 64 hexadecimal digits.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import after_check  # noqa: E402
import common  # noqa: E402
import pull_request  # noqa: E402
from github import PLACE, api  # noqa: E402


def ask(checksum, key):
    request = urllib.request.Request(f"https://www.virustotal.com/api/v3/files/{checksum}", headers={"x-apikey": key})
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            counts = json.loads(answer.read(5_000_000))["data"]["attributes"]["last_analysis_stats"]
    except urllib.error.HTTPError as error:
        return "does not know this file" if error.code == 404 else f"answered with {error.code}"
    return f"{int(counts['malicious'])} scanners say harmful, {int(counts['suspicious'])} suspicious, " \
           f"{int(counts['undetected'])} found nothing"


def main():
    key, number = os.environ.get("VIRUSTOTAL_KEY", ""), os.environ.get("NUMBER", "")
    if not key:
        return print("There is no key for VirusTotal, so this is skipped")
    if not number.isascii() or not number.isdigit():
        sys.exit("NUMBER has to be the number of a pull request")
    commit = api(f"{PLACE}/pulls/{int(number)}")["head"]["sha"]
    files = api(f"{PLACE}/pulls/{int(number)}/files?per_page=100", pages=True)
    ids, _ = pull_request.sort_paths(f["filename"] for f in files)
    for name in [n for n in ids if common.ID.fullmatch(n)][:4]:
        link = (after_check.read_entry(name, commit) or {}).get("linked")
        checksum = link.get("sha256") if isinstance(link, dict) else None
        if isinstance(checksum, str) and common.SHA256.fullmatch(checksum):
            print(f"{name}: VirusTotal {ask(checksum, key)}. https://www.virustotal.com/gui/file/{checksum}")
        else:
            print(f"{name}: has no linked file")
    return None


if __name__ == "__main__":
    main()
