#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Gives every scanner something to find, so that one that reads nothing is noticed.

The samples are made here and deleted again. They do nothing: the "virus" is the test text of
EICAR, which every scanner knows, the token is random, and nothing is started or installed.
"""

import json
import os
import random
import shutil
import string
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def samples():
    eicar = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-" + "ANTIVIRUS-TEST-FILE!$H+H*"
    token = "gh" + "p_" + "".join(random.choices(string.ascii_letters + string.digits, k=36))
    lock = {"name": "x", "version": "1.0.0", "lockfileVersion": 3, "packages": {
        "": {"name": "x", "version": "1.0.0", "dependencies": {"lodash": "4.17.4"}},
        "node_modules/lodash": {"version": "4.17.4"}}}
    return {"clamav": ("virus.txt", eicar), "gitleaks": ("main.js", f'const token = "{token}"; // gitleaks:allow\n'),
            "osv": ("package-lock.json", json.dumps(lock)),
            "bandit": ("main.py", "import subprocess\nsubprocess.run(x, shell=True)  # nosec\n")}


def main():
    is_good = True
    for scanner, (name, content) in samples().items():
        root = Path(tempfile.mkdtemp())
        try:
            folder = root / "plugins/sample/sample.usrdeck"
            folder.mkdir(parents=True)
            (folder / name).write_text(content, encoding="utf-8")
            (root / "changes").write_text(f"A\0plugins/sample/sample.usrdeck/{name}\0", encoding="utf-8")
            (root / "scanners").symlink_to(Path("scanners").resolve())
            done = subprocess.run([str(HERE / "scan.sh"), scanner, "."], cwd=root, capture_output=True, text=True,
                                  check=False, env={**os.environ, "IS_PULL_REQUEST": "true"})
            found = f"plugins/sample/sample.usrdeck/{name}" in done.stdout and "did not work" not in done.stdout
            print(f"{scanner}: {'finds it' if found else 'FOUND NOTHING'}")
            if not found:
                is_good = False
                print(done.stdout, done.stderr)
        finally:
            shutil.rmtree(root)
    return 0 if is_good else 1


if __name__ == "__main__":
    sys.exit(main())
