# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Talks to GitHub through `gh`, without a shell."""

import json
import os
import subprocess
from pathlib import Path

from common import HERE, REPOSITORY

PLACE = f"repos/{REPOSITORY}"


class Missing(Exception):
    pass


def api(path, method="GET", data=None, raw=False, pages=False):
    command = ["gh", "api", path, "--method", method]
    if raw:
        command += ["-H", "Accept: application/vnd.github.raw+json"]
    if pages:
        command += ["--paginate", "--slurp"]
    if data is not None:
        command += ["--input", "-"]
    done = subprocess.run(command, input=json.dumps(data).encode() if data is not None else None,
                          capture_output=True, check=False, timeout=120)
    if done.returncode:
        text = done.stderr.decode("utf-8", "replace")
        if "HTTP 404" in text:
            raise Missing(path)
        raise RuntimeError(f"GitHub refused {method} {path}: {text[:300]}")
    if raw:
        return done.stdout
    answer = json.loads(done.stdout or b"null")
    return [one for page in answer for one in page] if pages else answer


def hand_over(names):
    """Puts files of the checkout into a folder if they changed. The job in save.yml, which has the
    key for main and sees nothing else, takes them from there."""
    changed = subprocess.run(["git", "status", "--porcelain", "--", *names], cwd=HERE, capture_output=True,
                             text=True, check=True).stdout
    if not changed:
        print("Nothing has changed")
        return
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout
    folder = Path(os.environ["RUNNER_TEMP"]) / "catalogue"
    folder.mkdir()
    (folder / "base").write_text(head, encoding="utf-8")
    for name in names:
        (folder / name).write_bytes((HERE / name).read_bytes())
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write("changed=true\n")
    print("The next job saves it")
