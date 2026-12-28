# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Talks to GitHub through `gh`, without a shell."""

import json
import subprocess

from common import REPOSITORY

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
