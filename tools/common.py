# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""What the scripts share. Needs Python 3.11 or newer and nothing else."""

import dataclasses
import hashlib
import json
import os
import re
import stat
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REPOSITORY = "usrutils/usrdeck-plugins"

# What a plugin can be, and the folder in plugins/<id>/ that somebody copies.
KINDS = {
    "native": ("Native plugin", "{}.usrdeck"),
    "html": ("HTML widget", "{}.usrdeckweb"),
    "custom": ("Code for Custom", "{}.custom"),
    "icons": ("Icon pack", "{}"),
    "compiled": ("Compiled plugin", None),
    "other-app": ("Plugin made for another app", None),
    "included": ("Part of usrdeck", None),
}
LINKED = ("compiled", "other-app")
# The plugins that are built into usrdeck. Only they can have the kind included, and nobody else gets these ids.
BUILT_IN = ("spotify", "tidal", "openxlr", "discord", "weather", "soundboard")
CATEGORIES = {
    "time": "Time and weather",
    "music": "Music and sound",
    "system": "System and hardware",
    "home": "Home",
    "chat": "Chat and calls",
    "streaming": "Streaming and video",
    "games": "Games",
    "work": "Work and development",
    "icons": "Icons and looks",
    "fun": "Fun",
    "other": "Everything else",
}
PLATFORMS = {"linux": "Linux", "windows": "Windows"}
# What people see when usrdeck asks them, in short.
PERMISSIONS = {
    "system": "reads load and temperatures",
    "player": "sees and controls what plays",
    "sound": "reads and changes volumes",
    "notify": "shows notifications",
    "deck": "sees and changes pages",
    "actions": "presses keys like you",
    "open": "opens pages in your browser",
    "profiles": "reads and changes all profiles",
    "commands": "runs any program",
}
MIB = 1024 * 1024
ID = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,38}[a-z0-9])?")
LOGIN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")
SHA256 = re.compile(r"[0-9a-f]{64}")
# Of git: 40 characters, or 64 in newer repositories such as this one.
COMMIT = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
MAX_ENTRY = 64 * 1024


@dataclasses.dataclass(frozen=True)
class Finding:
    """`error` stops a pull request, `look` is for the eyes of a person."""

    level: str
    rule: str
    path: str
    line: int
    message: str
    excerpt: str = ""


def clean(text, most=200):
    """Makes text of strangers harmless for a terminal and for the log of GitHub.

    The log reads lines that start with :: and parts like ##[ as commands.
    """
    text = "".join(c if c.isprintable() else f"\\x{ord(c):02x}" for c in str(text))
    text = text.replace("##[", "## [").replace("::", ": :")
    return text if len(text) <= most else text[: most - 1] + "…"


def markdown(text, most=200):
    """The same for Markdown and HTML on GitHub, where @name also calls people."""
    text = clean(text, most).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"[\\`*_{}\[\]#|~$!]", lambda m: f"&#{ord(m[0])};", text)
    text = re.sub(r"(?i)\bwww\.", "www&#46;", text.replace("://", "&#58;//"))
    return text.replace("@", "@<!---->")


def read_toml(path, most=MAX_ENTRY):
    """Gives ({}, problem) instead of an exception."""
    try:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode):
            return {}, "is not a plain file"
        if info.st_size > most:
            return {}, f"is larger than {most // 1024} KiB"
        return tomllib.loads(Path(path).read_text(encoding="utf-8")), ""
    except FileNotFoundError:
        return {}, "is missing"
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, RecursionError) as error:
        return {}, f"cannot be read: {error}"


def walk(folder):
    """All names below a folder with their lstat, without following links."""
    found = []
    waiting = [Path(folder)]
    while waiting:
        for entry in sorted(os.scandir(waiting.pop()), key=lambda e: e.name):
            info = entry.stat(follow_symlinks=False)
            found.append((Path(entry.path), info))
            if stat.S_ISDIR(info.st_mode):
                waiting.append(Path(entry.path))
            if len(found) > 20_000:
                raise ValueError("there are more than 20,000 files")
    return found


def payload_name(entry):
    folder = KINDS.get(entry.get("kind"), ("", None))[1]
    return folder.format(entry.get("id")) if folder else None


def digest(folder, entry):
    """Of what people install. A review counts only for exactly this."""
    result = hashlib.sha256()

    def add(data):
        result.update(len(data).to_bytes(8, "big") + data)

    if entry.get("kind") in LINKED:
        add(json.dumps(entry.get("linked"), sort_keys=True, default=str).encode())
        return result.hexdigest()
    if entry.get("kind") == "included":
        add(str(entry.get("source")).encode())
        return result.hexdigest()
    root = Path(folder) / (payload_name(entry) or "-")
    if root.is_dir() and not root.is_symlink():
        for path, info in sorted(walk(root)):
            if stat.S_ISREG(info.st_mode):
                add(path.relative_to(root).as_posix().encode())
                add(path.read_bytes())
    return result.hexdigest()


def plugin_ids(root):
    folder = Path(root) / "plugins"
    if not folder.is_dir():
        return []
    return sorted(e.name for e in os.scandir(folder) if e.is_dir(follow_symlinks=False))


def load_all(root):
    """Entries that can be read, by id."""
    entries = {}
    for name in plugin_ids(root):
        entry, problem = read_toml(Path(root) / "plugins" / name / "entry.toml")
        if not problem:
            entries[name] = entry
    return entries


def permission_names(entry):
    some = entry.get("permissions", [])
    return [p.get("name") for p in some if isinstance(p, dict)] if isinstance(some, list) else []


def host_names(entry):
    some = entry.get("hosts", [])
    hosts = [h.get("name") for h in some if isinstance(h, dict)] if isinstance(some, list) else []
    allowed = [str(p).split(":", 1)[1] for p in permission_names(entry)
               if str(p).startswith("network:")]
    return [h for h in [*hosts, *allowed] if isinstance(h, str)]


def terms_version(root):
    match = re.search(r"^Version \*\*(\d{4}-\d\d-\d\d)\*\*$",
                      (Path(root) / "TERMS.md").read_text(encoding="utf-8"), re.M)
    return match[1]
