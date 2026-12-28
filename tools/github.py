# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Talks to GitHub through `gh`, without a shell."""

import base64
import json
import os
import subprocess

from common import HERE, REPOSITORY

PLACE = f"repos/{REPOSITORY}"


class Missing(Exception):
    pass


def api(path, method="GET", data=None, raw=False, pages=False, token=None):
    command = ["gh", "api", path, "--method", method]
    if raw:
        command += ["-H", "Accept: application/vnd.github.raw+json"]
    if pages:
        command += ["--paginate", "--slurp"]
    if data is not None:
        command += ["--input", "-"]
    done = subprocess.run(command, input=json.dumps(data).encode() if data is not None else None,
                          capture_output=True, check=False, timeout=120,
                          env={**os.environ, "GH_TOKEN": token} if token else None)
    if done.returncode:
        text = done.stderr.decode("utf-8", "replace")
        if "HTTP 404" in text:
            raise Missing(path)
        raise RuntimeError(f"GitHub refused {method} {path}: {text[:300]}")
    if raw:
        return done.stdout
    answer = json.loads(done.stdout or b"null")
    return [one for page in answer for one in page] if pages else answer


def commit(message, names):
    """Saves files of the checkout on main if they changed. No password is stored for git, and it
    fails when somebody else was faster, so nothing is ever overwritten."""
    changed = subprocess.run(["git", "status", "--porcelain", "--", *names], cwd=HERE, capture_output=True,
                             text=True, check=True).stdout
    if not changed:
        print("Nothing has changed")
        return
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()
    files = [{"path": n, "contents": base64.b64encode((HERE / n).read_bytes()).decode()} for n in names]
    answer = api("graphql", "POST", {
        "query": "mutation($input: CreateCommitOnBranchInput!) "
                 "{ createCommitOnBranch(input: $input) { commit { oid } } }",
        "variables": {"input": {
            "branch": {"repositoryNameWithOwner": REPOSITORY, "branchName": "main"},
            "message": {"headline": message}, "expectedHeadOid": head, "fileChanges": {"additions": files},
        }},
    }, token=os.environ.get("CATALOGUE_TOKEN"))
    if answer.get("errors"):
        raise RuntimeError(f"GitHub did not save it: {answer['errors'][0]['message'][:300]}")
    print("Saved", answer["data"]["createCommitOnBranch"]["commit"]["oid"][:10])
