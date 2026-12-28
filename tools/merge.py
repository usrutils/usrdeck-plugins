#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Merges a pull request and saves the catalogue. For maintainers, on their own computer.

python3 tools/merge.py 12                 shows pull request 12, asks, merges it and saves the catalogue
python3 tools/merge.py --list             only saves the catalogue
python3 tools/merge.py --problem ID ...   puts a warning at these plugins

It uses your own `gh` and git, because no workflow may write to main. It works in a temporary copy
of main, so your files stay as they are. What people sent is only read, and never started.
"""

import argparse
import contextlib
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import catalogue  # noqa: E402
import common  # noqa: E402
import github  # noqa: E402
import pull_request  # noqa: E402
from common import clean  # noqa: E402
from github import PLACE, api  # noqa: E402

REMOTE = f"https://github.com/{common.REPOSITORY}.git"
LIVE = f"https://raw.githubusercontent.com/{common.REPOSITORY}/main/index.json"
CHECK = ".github/workflows/check.yml"
AGAIN = "python3 tools/merge.py --list"
WARNING = "Something was found in it. It can be a false alarm."
# More than any plugin may have, so that nobody fills the disk.
MOST_FILES, MOST_BYTES = 6000, 64 * common.MIB


class Stop(Exception):
    """One sentence for the person at the terminal."""


def git(root, *arguments, data=None):
    # No programs that somebody has set up for git, and no questions for a password.
    command = ["git", "-c", f"core.hooksPath={os.devnull}", "-c", "credential.helper=",
               "-c", "credential.helper=!gh auth git-credential", *arguments]
    done = subprocess.run(command, cwd=root, input=data, capture_output=True, check=False, timeout=300,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"})
    if done.returncode:
        text = done.stderr.decode("utf-8", "replace").strip()
        raise Stop(f"git {arguments[0]} did not work: {clean(text, 600)}")
    return done.stdout


def ask(question):
    try:
        return input(f"{question} [y/n] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


# Before anything changes


def who():
    """The name and address for the commit, as git has them in this folder."""
    found = []
    for key in ("user.name", "user.email"):
        done = subprocess.run(["git", "config", key], cwd=common.HERE, capture_output=True, text=True, check=False)
        if not done.stdout.strip():
            raise Stop(f"git does not know your {key}. git config {key} \"…\" sets it. Everybody can read it later")
        found.append(done.stdout.strip())
    return found


def check_rights():
    try:
        rights = api(PLACE).get("permissions") or {}
    except (OSError, RuntimeError, github.Missing) as error:
        raise Stop(f"GitHub cannot be asked. Is gh there and signed in? gh auth login does it. "
                   f"{clean(error, 300)}") from error
    if not rights.get("admin"):
        raise Stop("Your account on GitHub is not an admin of this repository, and only admins can save on main")


def copy_main(folder):
    main = Path(folder) / "main"
    git(folder, "clone", "--quiet", "--branch", "main", REMOTE, str(main))
    if scripts(main) != scripts(common.HERE):
        raise Stop("Your tools/ are not the same as on main. Get the newest with git pull, and start again")
    return main


def scripts(root):
    return {p.name: p.read_bytes() for p in (Path(root) / "tools").iterdir() if p.is_file()}


# The pull request


def check_result(commit):
    """`Result` has to be green in the newest run for exactly this commit."""
    runs = [r for r in api(f"{PLACE}/actions/runs?event=pull_request&head_sha={commit}&per_page=100")["workflow_runs"]
            if r["head_sha"] == commit and r["path"].partition("@")[0] == CHECK]
    if not runs:
        raise Stop("The check did not run for the newest commit. For a new account, somebody has to allow it first")
    run = max(runs, key=lambda r: r["run_number"])
    if run["status"] != "completed":
        raise Stop("The check is still running. Wait for it, and start again")
    jobs = api(f"{PLACE}/actions/runs/{int(run['id'])}/jobs?filter=latest&per_page=100")["jobs"]
    if run["conclusion"] != "success" or [j["conclusion"] for j in jobs if j["name"] == "Result"] != ["success"]:
        raise Stop(f"Result is not green for the newest commit, so this cannot be merged. "
                   f"https://github.com/{common.REPOSITORY}/actions/runs/{int(run['id'])} says why")


def read_pull(number):
    try:
        pull = api(f"{PLACE}/pulls/{number}")
    except github.Missing as error:
        raise Stop(f"There is no pull request {number}") from error
    if pull["merged_at"]:
        raise Stop(f"Pull request {number} is merged already. {AGAIN} saves the catalogue")
    if pull["state"] != "open" or pull["draft"]:
        raise Stop(f"Pull request {number} is closed or a draft")
    if pull["base"]["ref"] != "main":
        raise Stop(f"Pull request {number} is not for main")
    if pull["mergeable"] is False:
        raise Stop(f"Pull request {number} does not fit to main any more. The author has to solve the conflict")
    if not common.COMMIT.fullmatch(pull["head"]["sha"]):
        raise Stop("GitHub gave something that is not a commit")
    return pull


def same(pull):
    """What must not change between the question and the merge."""
    return pull["head"]["sha"], pull["base"]["ref"], pull["title"], pull["body"], pull["user"]["login"]


def write_files(main, commit, ids, folder):
    """The plugins of this commit as plain files. git checkout is not used, because files of the pull
    request can change what it does."""
    count = size = 0
    for name in ids:
        for line in git(main, "ls-tree", "-r", "-l", "-z", commit, "--", f"plugins/{name}").split(b"\0"):
            if not line:
                continue
            about, _, raw = line.partition(b"\t")
            mode, _, blob, length = about.decode().split()
            path = raw.decode("utf-8", "replace")
            if mode not in ("100644", "100755"):
                raise Stop(f"{clean(path)} is a link and not a file")
            if any(p in ("", ".", "..") or p.lower() == ".git" for p in path.split("/")) or \
                    re.search(r"[\\:\0]", path):
                raise Stop(f"{clean(path)} is not a good name for a file")
            count, size = count + 1, size + int(length)
            if count > MOST_FILES or size > MOST_BYTES:
                raise Stop("The pull request is too large")
            target = Path(folder) / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(git(main, "cat-file", "blob", blob))


def look_into(main, pull, folder):
    """Goes through our rules again, with the files, the text and the rules of this moment."""
    commit, number = pull["head"]["sha"], int(pull["number"])
    git(main, "fetch", "--quiet", "origin", f"refs/pull/{number}/head")
    if git(main, "rev-parse", "FETCH_HEAD").decode().strip() != commit:
        raise Stop("There is a newer commit in the pull request. Start again")
    changes = pull_request.read_changes(git(main, "diff", "--no-renames", "--no-ext-diff", "--no-textconv",
                                            "--name-status", "-z", f"HEAD...{commit}"))
    if not changes:
        raise Stop("The pull request changes nothing")
    commits = pull_request.read_commits(git(main, "log", "--format=%H%x00%B%x00", f"HEAD..{commit}"))
    ids, others = pull_request.sort_paths(path for _, path in changes)
    write_files(main, commit, ids, folder)
    request = pull_request.PullRequest(main, folder, changes, pull["user"]["login"], pull["body"], commits)
    findings = sorted(set(request.run()), key=lambda f: (f.level != "error", f.path, f.line, f.rule))
    entries = {i: common.read_toml(Path(folder) / "plugins" / i / "entry.toml")[0] for i in ids}
    return changes, others, findings, entries, request.listed


def show(pull, changes, others, findings, entries, listed):
    """All of this comes from strangers, so every text goes through clean()."""
    number = int(pull["number"])
    print(f"\nPull request {number}: {clean(pull['title'])}")
    print(f"  from     {clean(pull['user']['login'])}")
    print(f"  commit   {pull['head']['sha']}, Result is green")
    print(f"  changes  {len(changes)} {'file' if len(changes) == 1 else 'files'}")
    print(f"  read it  https://github.com/{common.REPOSITORY}/pull/{number}/files")
    for name, entry in entries.items():
        what = "new" if name not in listed else "update" if entry else "is taken out"
        print(f"\n{clean(name)} ({what})")
        if not entry:
            continue
        for key in ("name", "version", "author", "kind", "license", "description", "account"):
            if entry.get(key):
                print(f"  {key:<12} {clean(entry[key])}")
        for key in ("permissions", "hosts"):
            for one in entry.get(key, []):
                print(f"  {'wants' if key == 'permissions' else 'server':<12} {clean(one['name'])}: {clean(one['why'])}")
        for key in ("source", "file"):
            if key in (entry.get("linked") or {}):
                print(f"  {'link ' + key:<12} {clean(entry['linked'][key], 400)}")
    if others:
        print("\nFiles of the repository itself:")
        for path in others[:40]:
            print(f"  {clean(path)}")
        if len(others) > 40:
            print(f"  and {len(others) - 40} more")
        if any(path.startswith((".github/", "tools/")) for path in others):
            print("  It changes workflows or scripts, so it could have changed its own checks. Read all of it")
    if findings:
        print("\nFor a person to look at:")
        for f in findings[:100]:
            more = f" ({clean(f.excerpt, 60)})" if f.excerpt else ""
            print(f"  {clean(f.path)}{f':{f.line}' if f.line else ''}  {clean(f.message, 400)}{more}")
        if len(findings) > 100:
            print(f"  and {len(findings) - 100} more")
    print("\nThe checks find known signs and prove nothing. REVIEWING.md says what to look at.")


def merge(number, commit):
    """GitHub merges only if this is still the newest commit."""
    done = subprocess.run(["gh", "pr", "merge", str(number), "--repo", common.REPOSITORY, "--squash", "--admin",
                           "--match-head-commit", commit], capture_output=True, text=True, check=False, timeout=120)
    if done.returncode:
        raise Stop(f"GitHub did not merge it, and nothing has changed: {clean(done.stderr.strip(), 400)}")


def wait_for_merge(main, number):
    for seconds in (0, 2, 5, 10, 20):
        time.sleep(seconds)
        pull = api(f"{PLACE}/pulls/{number}")
        commit = pull["merge_commit_sha"] or ""
        if pull["merged_at"] and common.COMMIT.fullmatch(commit):
            renew(main)
            if commit in git(main, "rev-list", "-50", "HEAD").decode().split():
                return
    raise Stop(f"Pull request {number} is merged, but main does not show it yet. In a minute, start {AGAIN}")


# The catalogue


def renew(main):
    git(main, "fetch", "--quiet", "origin", "main")
    git(main, "reset", "--quiet", "--hard", "origin/main")


def add_warnings(names, root, text=WARNING):
    """Puts entries into problems.toml, which the catalogue shows. Gives the new ones."""
    path = root / "problems.toml"
    listed = common.load_all(root)
    known = {(p.get("id"), p.get("digest")) for p in common.read_toml(path, common.MIB)[0].get("problems", [])}
    new = []
    for name in dict.fromkeys(names):
        if name not in listed:
            raise Stop(f"There is no plugin {clean(name)}")
        digest = common.digest(root / "plugins" / name, listed[name])
        if (name, digest) not in known:
            new.append(name)
            with open(path, "a", encoding="utf-8") as file:
                file.write(f'\n[[problems]]\nid = "{name}"\ndigest = "{digest}"\n'
                           f'since = "{datetime.date.today().isoformat()}"\ntext = {json.dumps(text, ensure_ascii=False)}\n')
    return new


def save(main, person, change=None):
    """Writes the catalogue from the newest main and pushes it. Somebody can be faster, so it tries again."""
    message = "docs: update the catalogue"
    for turn in range(3):
        renew(main)
        if change:
            message = change(main)
        for name, text in catalogue.pages(main).items():
            (main / name).write_text(text, encoding="utf-8")
        git(main, "add", "--", *pull_request.GENERATED, "problems.toml")
        if not git(main, "diff", "--cached", "--name-only"):
            print("The catalogue on main is current")
            return
        name, address = person
        git(main, "-c", f"user.name={name}", "-c", f"user.email={address}", "commit", "--quiet", "--signoff",
            "--message", message)
        try:
            git(main, "push", "--quiet", "origin", "HEAD:refs/heads/main")
        except Stop as error:
            here = git(main, "rev-parse", "HEAD^").decode().strip()
            git(main, "fetch", "--quiet", "origin", "main")
            if turn < 2 and git(main, "rev-parse", "origin/main").decode().strip() != here:
                continue  # Only somebody else's commit was in the way
            raise Stop(f"{error}\nThe catalogue is not saved. Your account has to be an admin that may bypass the "
                       "rules of main, and gh auth status has to show the scope repo") from error
        print(f"Saved the catalogue: {git(main, 'rev-parse', 'HEAD').decode().strip()[:10]} {message}")
        return


def check_live(main, waits=(0, 5, 15, 30)):
    """Is it what people and usrdeck get now?"""
    wanted = (main / "index.json").read_bytes()
    head = git(main, "rev-parse", "HEAD").decode().strip()
    if api(f"{PLACE}/git/ref/heads/main")["object"]["sha"] != head:
        print("Somebody has changed main since then. The workflow Catalogue says if the list is still current")
        return
    for seconds in waits:
        time.sleep(seconds)
        with contextlib.suppress(urllib.error.URLError, TimeoutError), \
                urllib.request.urlopen(LIVE, timeout=20) as answer:
            if answer.read(16 * common.MIB) == wanted:
                print("It is live")
                return
    print("It is on main. GitHub can give out the old index.json for about five more minutes")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("number", nargs="?", type=int, help="of the pull request")
    what.add_argument("--list", action="store_true", help="only save the catalogue")
    what.add_argument("--problem", nargs="+", metavar="ID", help="put a warning at these plugins")
    parser.add_argument("--text", default=WARNING, help="one sentence for the warning, which people see in usrdeck")
    options = parser.parse_args()
    is_merged = False
    try:
        person = who()
        check_rights()
        with tempfile.TemporaryDirectory() as folder:
            root = copy_main(folder)
            change = None
            if options.number is not None:
                pull = read_pull(options.number)
                check_result(pull["head"]["sha"])
                about = look_into(root, pull, Path(folder) / "sent")
                if errors := [f for f in about[2] if f.level == "error"]:
                    for f in errors:
                        print(f"  Fix: {clean(f.path)}  {clean(f.message, 400)}")
                    raise Stop("Our rules find something to fix now, so this cannot be merged")
                show(pull, *about)
                print(f"The catalogue is saved as {person[0]} <{person[1]}>, which everybody can read.")
                if not ask(f"Merge pull request {options.number}?"):
                    raise Stop("Nothing was merged")
                if same(read_pull(options.number)) != same(pull):
                    raise Stop("The pull request has changed in the meantime. Nothing was merged. Start again")
                check_result(pull["head"]["sha"])
                merge(options.number, pull["head"]["sha"])
                is_merged = True
                print("Merged")
                wait_for_merge(root, options.number)
            elif options.problem:
                if len(options.text) > 200 or not options.text.isprintable():
                    raise Stop("The text can have 200 characters at most, on one line")
                add_warnings(options.problem, root, options.text)
                if not ask(f"Tell people not to install {', '.join(options.problem)}? \"{options.text}\""):
                    raise Stop("Nothing was changed")

                def change(main):
                    names = add_warnings(options.problem, main, options.text)
                    return f"fix: a warning for {', '.join(names or options.problem)}"
            save(root, person, change)
            check_live(root)
    except (Stop, RuntimeError, github.Missing, subprocess.SubprocessError, OSError, SystemExit,
            KeyboardInterrupt) as error:
        print(f"\n{str(error) or 'Stopped'}", file=sys.stderr)
        if is_merged:
            print(f"The pull request is merged, but the catalogue is not saved yet. {AGAIN} does only that",
                  file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
