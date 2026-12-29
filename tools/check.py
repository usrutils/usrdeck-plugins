#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Checks plugins. It only reads files and never runs, imports or installs anything of them.

python3 tools/check.py             all plugins
python3 tools/check.py moon dice   only these

It finds known signs. It cannot prove that something is harmless.
"""

import argparse
import dataclasses
import fnmatch
import hashlib
import json
import re
import stat
import struct
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import licenses  # noqa: E402
import results  # noqa: E402
import rules  # noqa: E402
from common import Finding, clean  # noqa: E402

KIB, MIB = 1024, 1024 * 1024
MAX_FILE = MIB
MAX_TEXT = 512 * KIB
MAX_PREVIEW = 512 * KIB
# (files, bytes) of a whole folder in plugins/
LIMITS = {"icons": (5000, 20 * MIB)}
USUAL_LIMIT = (300, 5 * MIB)
MAX_CUSTOM = 512 * KIB
LONG_LINE, VERY_LONG_LINE = 500, 1500

TEXT = {"id", "name", "kind", "author", "version", "description", "category", "usrdeck", "listing",
        "terms", "preview"}
OPTIONAL = {"license", "homepage", "source", "account"}
LISTS = {"tags", "platforms", "tested", "needs"}
TABLES = {
    "permissions": ({"name", "why"}, set()),
    "hosts": ({"name", "why"}, set()),
    "artwork": ({"license", "files"},
                {"author", "source", "license_url", "changed", "changes", "own_work"}),
    "parts": ({"license", "files", "author", "source"}, set()),
}
LINK_KEYS = {"source", "commit", "file", "sha256"}
LINK_HOSTS = ("github.com", "gitlab.com", "codeberg.org")

ARTWORK_FILES = {".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".wav", ".ogg", ".mp3", ".flac"}
FONT_FILES = {".ttf", ".otf", ".woff", ".woff2"}
SURE_CODE = rules.PY | rules.JS - {".svg"} | rules.SHELL | {".css", ".bat", ".cmd", ".ps1", ".rs", ".go",
            ".c", ".cc", ".cpp", ".h", ".hpp", ".java", ".kt", ".cs", ".lua", ".rb", ".pl", ".php",
            ".nim", ".zig"}
WORDS = {".md", ".txt", ".rst"}
LICENSE_NAME = re.compile(r"(?i)(?:LICEN[CS]E|COPYING)(?:[.-][\w.-]+)?")
ABOUT_FILES = {"plugin.toml", "widget.toml", "pack.toml", "entry.toml"}
SVG_CODE = re.compile(r"(?i)<script|\son[a-z]+\s*=|javascript:|<foreignObject|<!ENTITY|<\?xml-stylesheet")
SVG_OUTSIDE = re.compile(r"(?i)(?:href|src)\s*=\s*[\"']\s*(?!#|data:image/)[^\"'\s]|url\(\s*[\"']?(?!#)[^)\s]|@import")
RESERVED = {"builtin", "web", "strip", "image", "usrdeck", "usrutils", *common.BUILT_IN}
SOURCE_OF_USRDECK = re.compile(rf"https://github\.com/usrutils/usrdeck/tree/{common.COMMIT.pattern}/[a-z0-9_/-]+")
GUIDE = re.compile(r"https://deck\.usrutils\.org/guide/[a-z0-9-]+/")
WINDOWS_NAMES = re.compile(r"(?i)(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?")
SETTINGS_OF_TOOLS = {"osv-scanner.toml", "bandit.yaml", "bandit.yml", "gitleaks.toml", "sonar-project.properties"}

PLUGIN_KEYS = {"name", "version", "author", "description", "homepage", "command", "start", "actions",
               "conditions", "wants", "api", "soundboard", "sections"}
WIDGET_KEYS = {"name", "version", "author", "description", "homepage", "icon", "places", "width",
               "ignores_press", "frames_per_second", "wants", "fields", "section"}
PACK_KEYS = {"name", "author", "license", "url", "styles"}
ACTION_KEYS = {"id", "name", "note", "icon", "places", "width", "ignores_press", "turns_pressed",
               "presses_twice", "fields", "section"}
FIELD_TYPES = {"text", "number", "switch", "choice", "color", "file", "folder", "program", "shortcut"}
# What a page uses of the usrdeck object, and the permission for it.
USES = [(re.compile(p), name) for p, name in [
    (r"\busrdeck\.system\s*\(", "system"), (r"\busrdeck\.player\b", "player"),
    (r"\busrdeck\.sound\b", "sound"), (r"\busrdeck\.notify\s*\(", "notify"),
    (r"\busrdeck\.open\s*\(", "open"), (r"\busrdeck\.deck\.input\b", "actions"),
    (r"\busrdeck\.deck\.(?!input)", "deck"), (r"\busrdeck\.profiles\b", "profiles"),
    (r"\busrdeck\.run(?:Action)?\s*\(", "commands"),
    (r"\busrdeck\.on\(\s*[\"'](system|player|sound|deck|profiles)[\"']", None),
    (r"\busrdeck\.on\(\s*[\"']input[\"']", "actions"),
    (r"\busrdeck\.plugins\.([\w-]+)", "plugin:"), (r"\busrdeck\.plugins\[\s*[\"']([\w.-]+)", "plugin:"),
]]


class Check:
    """Collects what is wrong with one plugin."""

    def __init__(self, root, name):
        self.root = Path(root)
        self.name = name
        self.folder = self.root / "plugins" / name
        self.findings = []
        self.entry = {}
        self.files = {}  # Path below the folder -> bytes. Only plain files of a normal size

    def add(self, level, rule, message, path="", line=0, excerpt=""):
        where = f"plugins/{self.name}/{path}" if path else f"plugins/{self.name}"
        self.findings.append(Finding(level, rule, where, line, message, excerpt))

    def error(self, rule, message, path="entry.toml", **more):
        self.add("error", rule, message, path, **more)

    def look(self, rule, message, path="entry.toml", **more):
        self.add("look", rule, message, path, **more)

    def run(self):
        self.read_files()
        self.entry, problem = common.read_toml(self.folder / "entry.toml")
        if problem:
            self.error("entry", f"entry.toml {problem}")
            self.look_into_files()
            return self.findings
        self.check_entry()
        self.check_folder()
        manifest = self.check_manifest()
        self.look_into_files()
        self.check_licenses()
        self.check_uses(manifest)
        return self.findings

    # Files

    def read_files(self):
        most_files, most_bytes = LIMITS.get(self.kind_unread(), USUAL_LIMIT)
        try:
            found = common.walk(self.folder)
        except (OSError, ValueError) as error:
            return self.error("files", f"the folder cannot be read: {error}", "")
        count = size = 0
        seen = {}
        parents = {path.parent for path, _ in found}
        for path, info in found:
            name = path.relative_to(self.folder).as_posix()
            self.check_name(name)
            other = seen.setdefault(name.lower(), name)
            if other != name:
                self.error("name", f"there is also {other}. On Windows they are the same file", name)
            if stat.S_ISLNK(info.st_mode):
                self.error("link", "is a link. Links can lead out of the folder", name)
            elif stat.S_ISDIR(info.st_mode):
                if path not in parents:
                    self.error("folder", "is empty. In git that is a link to another repository", name)
            elif not stat.S_ISREG(info.st_mode):
                self.error("link", "is not a plain file", name)
            else:
                count += 1
                size += info.st_size
                if info.st_size > MAX_FILE:
                    self.error("size", f"is larger than {MAX_FILE // KIB} KiB", name)
                elif size <= most_bytes and count <= most_files:
                    self.files[name] = path.read_bytes()
        if count > most_files:
            self.error("size", f"has more than {most_files} files", "")
        if size > most_bytes:
            self.error("size", f"is larger than {most_bytes // MIB} MiB", "")
        return None

    def kind_unread(self):
        return common.read_toml(self.folder / "entry.toml")[0].get("kind")

    def check_name(self, name):
        last = name.rsplit("/", 1)[-1]
        if not re.fullmatch(r"[A-Za-z0-9_+@ ().,-]+", last) or last.endswith((" ", ".")):
            self.error("name", "use only letters, digits, spaces and . _ - in names of files", name)
        if last.startswith("."):
            self.error("name", "hidden files do not belong here. Some of them change how git and "
                               "scanners read a folder", name)
        if WINDOWS_NAMES.fullmatch(last):
            self.error("name", "Windows cannot have a file with this name", name)
        if last.lower() in SETTINGS_OF_TOOLS:
            self.error("name", "changes what scanners report", name)
        if name.count("/") > 10 or len(name) > 180:
            self.error("name", "is too deep or too long", name)

    def look_into_files(self):
        for name, data in self.files.items():
            suffix = PurePosixPath(name).suffix.lower()
            if suffix in rules.RUNNABLE:
                self.error("binary", "programs and archives do not belong here. Send the source", name)
                continue
            kind = next((what for start, what in rules.MAGIC if data.startswith(start)), None)
            if data[257:262] == b"ustar":
                kind = "a tar archive"
            text = None
            if b"\0" not in data:
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    pass
            if kind and (text is None or not kind.startswith(("a program for Windows", "a bzip2"))):
                self.error("binary", f"is {kind}. Send the source", name)
            elif suffix in ARTWORK_FILES - {".svg"} or suffix in FONT_FILES:
                self.check_media(name, suffix, data)
            elif text is None:
                self.error("binary", "is not text and not a picture, sound or font that is known here", name)
            else:
                self.check_text(name, suffix, text)

    def check_media(self, name, suffix, data):
        what = media_type(data)
        same = {".jpeg": ".jpg", ".oga": ".ogg"}
        if what != same.get(suffix, suffix):
            return self.error("binary", f"is not a {suffix[1:]} file inside", name)
        if what == ".png" and png_end(data) != len(data):
            self.error("binary", "has more data after the end of the picture", name)
        elif what == ".jpg" and not data.rstrip(b"\0").endswith(b"\xff\xd9"):
            self.look("binary", "has more data after the end of the picture", name)
        elif what in (".webp", ".wav") and not 0 <= len(data) - 8 - struct.unpack("<I", data[4:8])[0] <= 1:
            self.look("binary", "has another length than it says", name)
        if suffix in FONT_FILES:
            self.look("font", "is a font. Its license has to be approved by the OSI, such as OFL-1.1", name)
        return None

    def check_text(self, name, suffix, text):
        last = PurePosixPath(name).name
        is_words = suffix in WORDS or LICENSE_NAME.fullmatch(last) is not None
        if len(text) > MAX_TEXT:
            self.error("size", f"is text with more than {MAX_TEXT // KIB} KiB", name)
            return
        if suffix in rules.SCRIPTS_TO_LOOK_AT:
            self.look("script", "is a script for a shell or a starter. Read all of it", name)
        if suffix == ".svg":
            if SVG_OUTSIDE.search(text):
                self.error("svg", "loads something from outside of the file", name)
            if SVG_CODE.search(text):
                self.look("svg", "has code in it and counts as code", name)
        if last == "requirements.txt":
            self.check_requirements(name, text)
        if last == "package.json":
            self.check_package(name, text)
        for number, line in enumerate(text.splitlines(), 1):
            self.check_line(name, suffix, number, line, is_words)

    def check_line(self, name, suffix, number, line, is_words):
        for pattern, level, message in [
            (rules.TURNS_TEXT, "error", "has characters that turn the direction of text, so it reads "
                                        "different from what it does"),
            (rules.INVISIBLE, "error", "has characters that nobody can see"),
            (rules.CONTROL, "error", "has control characters"),
            (rules.MAYBE_HIDDEN, "look", "has special characters that may not be visible"),
            (rules.LOOKS_LATIN, "look", "mixes letters that look the same but are not"),
        ]:
            # The mark at the start of a file is only a mark.
            if pattern.search(line[1:] if number == 1 and line.startswith("\ufeff") else line):
                self.add(level, "hidden-text", message, name, number)
        for _, level, pattern, message, _ in rules.SECRETS:
            if pattern.search(line):
                self.add(level, "secret", message, name, number)
                break
        if suffix != ".svg" and not is_words:
            if len(line) > VERY_LONG_LINE:
                self.error("long-line", f"has a line with {len(line)} characters. Send the source as you "
                                        "wrote it, not a small version of it", name, line=number)
            elif len(line) > LONG_LINE:
                self.look("long-line", f"has a line with {len(line)} characters", name, line=number)
        if suffix != ".svg" or "base64" in line:
            for _, level, pattern, message, _ in rules.BLOBS:
                if pattern.search(line):
                    self.add("look" if is_words else level, "blob", message, name, number)
                    break
        for rule, level, pattern, message, only in rules.CODE:
            if only and suffix not in only and not (suffix == "" and not is_words):
                continue
            match = pattern.search(line)
            if match:
                # Texts can talk about something without doing it.
                self.add("look" if is_words else level, rule, message, name, number, match[0])

    def check_requirements(self, name, text):
        for number, line in enumerate(text.splitlines(), 1):
            line = line.split(" #")[0].strip().rstrip("\\").strip()
            if line and not line.startswith(("#", "--hash=")) and not re.fullmatch(
                    r"[A-Za-z0-9._-]+(?:\[[\w,-]+\])?==[\w.!+-]+(?:\s*;[^@]*)?(?:\s+--hash=sha256:[0-9a-f]{64})*", line):
                self.error("dependency", "name an exact version, such as requests==2.32.0", name, line=number)

    def check_package(self, name, text):
        try:
            data = json.loads(text)
            some = {k: v for key in ("dependencies", "optionalDependencies", "devDependencies")
                    for k, v in data.get(key, {}).items()}
            scripts = set(data.get("scripts", {}))
        except (ValueError, AttributeError, RecursionError):
            return self.error("dependency", "is not a package.json that can be read", name)
        for package, version in some.items():
            if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[\w.]+)?", str(version)):
                self.error("dependency", f"name an exact version of {package}, such as 1.2.3", name)
        if some and PurePosixPath(name).with_name("package-lock.json").as_posix() not in self.files:
            self.error("dependency", "needs its package-lock.json beside it", name)
        for script in sorted(scripts & {"preinstall", "install", "postinstall", "prepare"}):
            self.error("dependency", f"runs {script} by itself when somebody installs it", name)
        return None

    # entry.toml

    def check_entry(self):
        entry = self.entry
        for key in sorted(set(entry) - TEXT - OPTIONAL - LISTS - set(TABLES) - {"linked"}):
            self.error("entry", f"does not know the key {key!r}. docs/entry.md lists all of them")
        for key in sorted(TEXT):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                self.error("entry", f"needs {key}, a text")
                entry[key] = ""
        for key in OPTIONAL & set(entry):
            if not isinstance(entry[key], str):
                self.error("entry", f"{key} has to be a text")
                del entry[key]
        for key in LISTS & set(entry):
            if not isinstance(entry[key], list) or not all(isinstance(v, str) for v in entry[key]):
                self.error("entry", f"{key} has to be a list of texts")
                del entry[key]
        for key, (needed, more) in TABLES.items():
            entry[key] = self.tables(key, needed, more)
        self.check_words()

        if entry["id"] != self.name or not common.ID.fullmatch(self.name):
            self.error("id", "id has to be the name of the folder: small letters, digits and -, at most 40")
        if entry["kind"] == "included":
            self.check_included()
        elif self.name in RESERVED:
            self.error("id", f"{self.name} belongs to usrdeck itself. Choose another id")
        if entry["kind"] not in common.KINDS:
            self.error("entry", f"kind has to be one of {', '.join(common.KINDS)}")
        if entry["category"] not in common.CATEGORIES:
            self.error("entry", f"category has to be one of {', '.join(common.CATEGORIES)}")
        if entry["author"] and not common.LOGIN.fullmatch(entry["author"]):
            self.error("entry", "author has to be your name on GitHub, without @")
        if entry["version"] and not re.fullmatch(r"\d+(?:\.\d+){0,3}(?:-[a-z0-9.]+)?", entry["version"]):
            self.error("entry", "version has to look like 1.0 or 1.2.3")
        if entry["usrdeck"] and not re.fullmatch(r"\d+(?:\.\d+)?-r(?:wx?)?", entry["usrdeck"]):
            self.error("entry", "usrdeck is the oldest version it works with, such as 1-rw")
        platforms = entry.get("platforms", [])
        if not platforms or set(platforms) - set(common.PLATFORMS):
            self.error("entry", "platforms has to be a list with linux, windows or both")
        if set(entry.get("tested", [])) - set(platforms):
            self.error("entry", "tested can only have what is in platforms")
        for tag in entry.get("tags", []):
            if not re.fullmatch(r"[a-z0-9-]{2,24}", tag):
                self.error("entry", f"the tag {tag!r} needs 2 to 24 small letters, digits or -")
        if len(entry.get("tags", [])) > 8:
            self.error("entry", "8 tags are the most")
        for key in ("homepage", "source"):
            if entry.get(key):
                self.check_address(key, entry[key])
        if entry["listing"] and entry["listing"] != "MIT":
            self.error("terms", 'listing has to be "MIT". It is about the text of the entry and not '
                                "about your plugin, see TERMS.md")
        if entry["terms"] and not re.fullmatch(r"\d{4}-\d\d-\d\d", entry["terms"]):
            self.error("terms", "terms has to be the version of TERMS.md that you agreed to")
        self.check_preview()
        self.check_permissions()
        if entry["kind"] in common.LINKED:
            self.check_link()
        elif "linked" in entry:
            self.error("entry", "linked is only for the kinds compiled and other-app")

    def tables(self, key, needed, more):
        some = self.entry.get(key, [])
        if not isinstance(some, list) or not all(isinstance(t, dict) for t in some):
            self.error("entry", f"write {key} as [[{key}]]")
            return []
        good = []
        for table in some:
            wrong = sorted(set(table) - needed - more)
            missing = sorted(n for n in needed if not table.get(n))
            if wrong or missing:
                self.error("entry", f"[[{key}]] " + "; ".join(
                    [f"needs {n}" for n in missing] + [f"does not know {n!r}" for n in wrong]))
                continue
            files = table.get("files", [])
            texts = needed | more - {"files", "changed", "own_work"}
            is_good = all(isinstance(table.get(n, ""), str) for n in texts - {"files"}) and \
                isinstance(files, list) and all(isinstance(f, str) for f in files) and \
                all(isinstance(table.get(n, False), bool) for n in ("changed", "own_work"))
            if is_good:
                good.append(table)
            else:
                self.error("entry", f"[[{key}]] has a value of the wrong type")
        return good

    def check_words(self):
        """What strangers read in the catalogue."""
        entry = self.entry
        for key, most in (("name", 40), ("description", 160), ("account", 160)):
            if len(entry.get(key, "")) > most:
                self.error("entry", f"{key} can have {most} characters at most")
        words = [("name", entry["name"]), ("description", entry["description"]),
                 ("account", entry.get("account", "")), *(("needs", n) for n in entry.get("needs", []))]
        for key in ("permissions", "hosts"):
            words += [(f"why of {p['name']}", p["why"]) for p in entry[key]]
        for key, text in words:
            if re.search(r"[<>|`\[\]\n\r]|https?:|www\.", text):
                self.error("entry", f"{key} is plain text, without addresses and without < > | ` [ ]")
            if len(text) > 200:
                self.error("entry", f"{key} can have 200 characters at most")
        raw = self.files.get("entry.toml", b"").decode("utf-8", "replace")
        if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", raw):
            self.error("personal", "leave out mail addresses. The name on GitHub is enough")
        if rules.BRANDS.fullmatch(entry["name"].strip()):
            self.error("brand", "the name is only the name of another product. Say what it does, such as "
                                f"\"Controls for {entry['name'].strip()}\"")
        elif rules.BRANDS.search(entry["name"]):
            self.look("brand", "the name has the name of another product in it. It must not look like it "
                               "comes from there, so \"for …\" is better, or a name of its own")
        if rules.BIG_WORDS.search(entry["name"] + " " + entry["description"]):
            self.look("brand", "name or description promise something, such as official or safe")

    def check_address(self, key, address):
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[\w./~%+#=&?-]*)?", address):
            self.error("entry", f"{key} has to be an address with https://, without special characters")
            return False
        return True

    def check_preview(self):
        name = self.entry["preview"]
        if not name:
            return
        data = self.files.get(name)
        if data is None or not re.fullmatch(r"preview\.(?:png|jpg|webp|svg)", name):
            self.error("preview", "preview has to be a file preview.png, .jpg, .webp or .svg beside entry.toml")
        elif len(data) > MAX_PREVIEW:
            self.error("preview", f"can have {MAX_PREVIEW // KIB} KiB at most", name)
        elif name.endswith(".svg") and SVG_CODE.search(data.decode("utf-8", "replace")):
            self.error("preview", "cannot have code in it", name)

    def check_permissions(self):
        seen = set()
        for one in self.entry["permissions"]:
            name = one["name"]
            if not is_permission(name):
                self.error("permission", f"{name!r} is not a permission of usrdeck")
            if name in seen:
                self.error("permission", f"{name} is there twice")
            seen.add(name)
            if name in ("commands", "profiles"):
                self.look("permission", f"{name} gives away the whole account of the user. Is there "
                                        "another way?")
        for one in self.entry["hosts"]:
            if one["name"] == "*" and self.entry["kind"] == "included":
                continue  # Another program names the address, so nobody knows it before
            if not is_server(one["name"]):
                self.error("host", f"{one['name']!r} is not the name of a server, such as example.org")

    def check_included(self):
        """A plugin that is a part of usrdeck. pull_request.py makes sure that a maintainer sends it."""
        entry = self.entry
        if self.name not in common.BUILT_IN:
            self.error("id", f"with the kind included, id has to be one of {', '.join(common.BUILT_IN)}")
        if not SOURCE_OF_USRDECK.fullmatch(entry.get("source", "")):
            self.error("entry", "source has to be the folder in usrdeck at a full commit, such as "
                                "https://github.com/usrutils/usrdeck/tree/COMMIT/crates/weather")
        if not GUIDE.fullmatch(entry.get("homepage", "")):
            self.error("entry", "homepage has to be its page in the guide, such as "
                                "https://deck.usrutils.org/guide/weather/")
        if entry["version"] != entry["usrdeck"]:
            self.error("entry", "version has to be the same as usrdeck, because it has no version of its own")
        for key in ("permissions", "artwork", "parts"):
            if entry[key]:
                self.error("entry", f"{key} is not for the kind included")

    def check_link(self):
        link = self.entry.get("linked")
        if not isinstance(link, dict) or set(link) != LINK_KEYS or \
                not all(isinstance(v, str) for v in link.values()):
            self.error("link", "needs [linked] with source, commit, file and sha256, and nothing else")
            self.entry["linked"] = {}
            return
        if not is_source(link["source"]):
            self.error("link", f"source has to be a public repository on {', '.join(LINK_HOSTS)}, "
                               "such as https://github.com/name/project")
        if not common.COMMIT.fullmatch(link["commit"]):
            self.error("link", "commit has to be the full commit with 40 or 64 characters, not a branch or tag")
        if not common.SHA256.fullmatch(link["sha256"]):
            self.error("link", "sha256 has to be the checksum with 64 small characters")
        if not is_release(link["file"], link["source"]):
            self.error("link", "file has to be a file of a release in the same repository")

    # The folder that people install

    def check_folder(self):
        entry = self.entry
        payload = common.payload_name(entry)
        for name in self.files:
            top, _, rest = name.partition("/")
            is_known = top == payload if rest else (
                top in ("entry.toml", "README.md", entry["preview"]) or LICENSE_NAME.fullmatch(top))
            if not is_known and not (rest and top == "LICENSES"):
                where = f"Put it into {payload}/" if payload else "This kind has no files of its own"
                self.error("folder", f"does not belong here. {where}", name)
        if payload and not any(name.startswith(payload + "/") for name in self.files):
            self.error("folder", f"needs the folder {payload}/ with the {common.KINDS[entry['kind']][0]}", "")

    def check_manifest(self):
        """Gives plugin.toml, widget.toml or pack.toml, if there is one."""
        entry = self.entry
        payload, kind = common.payload_name(entry), entry["kind"]
        if kind == "custom":
            names = {n.split("/", 1)[1] for n in self.files if n.startswith(f"{payload}/")}
            wrong = {n for n in names - {"index.html", "style.css", "main.js"} if not LICENSE_NAME.fullmatch(n)}
            if wrong or not names & {"index.html", "main.js"}:
                self.error("manifest", "can have index.html, style.css, main.js and a license file, and "
                                       "nothing else", payload)
            size = sum(len(self.files[f"{payload}/{n}"]) for n in names if not LICENSE_NAME.fullmatch(n))
            if size > MAX_CUSTOM:
                self.error("size", f"Custom takes {MAX_CUSTOM // KIB} KiB at most", payload)
            return {}
        file = {"native": "plugin.toml", "html": "widget.toml", "icons": "pack.toml"}.get(kind)
        if not file or not payload:
            return {}
        path = f"{payload}/{file}"
        manifest, problem = common.read_toml(self.folder / path, 256 * KIB)
        if problem:
            self.error("manifest", problem, path)
            return {}
        known = {"native": PLUGIN_KEYS, "html": WIDGET_KEYS, "icons": PACK_KEYS}[kind]
        for key in sorted(set(manifest) - known):
            self.error("manifest", f"usrdeck does not know the key {key!r}", path)
        same = {"name"} if kind == "icons" else {"name", "version"}
        for key in sorted(same):
            if manifest.get(key) != entry[key]:
                self.error("manifest", f"has another {key} than entry.toml", path)
        if kind == "icons":
            if not any(PurePosixPath(n).suffix.lower() in (".svg", ".png") for n in self.files
                       if n.startswith(f"{payload}/")):
                self.error("manifest", "there are no SVG or PNG files", payload)
            return manifest
        wants = manifest.get("wants", [])
        wants = wants if isinstance(wants, list) else []
        ours = set(map(str, common.permission_names(entry)))
        for name in sorted(set(map(str, wants)) - ours):
            self.error("permission", f"{file} wants {name}, but entry.toml does not say why")
        for name in sorted(ours - set(map(str, wants))):
            self.error("permission", f"entry.toml has {name}, but {file} does not want it")
        self.check_parts_of(manifest, path, kind)
        return manifest

    def check_parts_of(self, manifest, path, kind):
        def tables(where, key):
            some = where.get(key, [])
            if isinstance(some, list) and all(isinstance(t, dict) for t in some):
                return some
            self.error("manifest", f"{key} has the wrong form", path)
            return []

        self.check_sections(manifest, path, kind)
        folder = path.rsplit("/", 1)[0]
        actions = tables(manifest, "actions") if kind == "native" else [manifest]
        for action in actions:
            if kind == "native":
                for key in sorted(set(action) - ACTION_KEYS):
                    self.error("manifest", f"usrdeck does not know the key {key!r} of an action", path)
                if not action.get("id") or not action.get("name"):
                    self.error("manifest", "every action needs id and name", path)
            places = action.get("places", None if kind == "native" else ["strip"])
            if not isinstance(places, list) or not places or not set(map(str, places)) <= {"key", "dial", "strip"}:
                self.error("manifest", "places has to be a list with key, dial or strip", path)
            icon = action.get("icon", "a:b")
            if str(icon).startswith(("simple-icons:", "si:")):
                self.look("brand", f"shows the logo {icon}. Is it only there to say what this works with?", path)
            elif ":" not in str(icon) and f"{folder}/{icon}" not in self.files:
                self.error("manifest", f"there is no icon {icon!r}", path)
            for field in tables(action, "fields"):
                if field.get("type") not in FIELD_TYPES or not field.get("key") or not field.get("label"):
                    self.error("manifest", "every field needs key, label and a type that usrdeck knows", path)
        if kind == "html":
            if f"{folder}/index.html" not in self.files:
                self.error("manifest", "there is no index.html", folder)
            return
        command = manifest.get("command")
        if not isinstance(command, list) or not command or not all(isinstance(c, str) for c in command):
            self.error("manifest", "needs command, a list such as [\"python3\", \"main.py\"]", path)
            return
        if "/" in command[0] or "\\" in command[0]:
            name = PurePosixPath(folder, command[0]).as_posix()
            if ".." in command[0] or command[0].startswith("/") or name not in self.files:
                self.error("manifest", f"there is no file {command[0]!r} in the folder", path)
        elif command[0] not in self.entry.get("needs", []):
            self.error("manifest", f"name {command[0]!r} in needs, because people have to have it", path)
        if command[0].rsplit("/")[-1] in ("sh", "bash", "cmd", "powershell", "pwsh") or \
                any(c in ("-c", "-e", "--eval", "/c") for c in command[1:]):
            self.look("manifest", "starts a shell or code in the command. Look at what it does", path)

    def check_sections(self, manifest, path, kind):
        """Headings in the action list."""
        actions = manifest.get("actions", []) if kind == "native" else []
        names = [a["section"] for a in actions if isinstance(a, dict) and "section" in a] \
            if isinstance(actions, list) else []
        some = manifest.get("sections", []) if kind == "native" else \
            [manifest["section"]] if "section" in manifest else []
        if not some and not names:
            return
        self.look("manifest", "has sections, which older versions of usrdeck refuse. Is the version in usrdeck of "
                              "entry.toml one that knows them?", path)
        keys = {"id", "title", "icon"} if kind == "native" else {"title", "icon"}
        if not isinstance(some, list) or len(some) > 8 or not all(
                isinstance(s, dict) and set(s) <= keys and keys - set(s) <= {"icon"} and
                all(isinstance(v, str) for v in s.values()) and 0 < len(s["title"]) <= 40 for s in some):
            self.error("manifest", f"sections need {' and '.join(sorted(keys - {'icon'}))}, with 40 characters at most in "
                                   "title, and can have icon. 8 are the most", path)
        elif kind == "native" and {str(n) for n in names} - {s["id"] for s in some}:
            self.error("manifest", "an action names a section that is not in sections", path)

    # Licenses

    def covered(self, tables):
        """Which files each table is about, by the patterns in it."""
        result = []
        for table in tables:
            some = {n for n in self.files for p in table["files"] if fnmatch.fnmatchcase(n, p)}
            for pattern in table["files"]:
                if not any(fnmatch.fnmatchcase(n, pattern) for n in self.files):
                    self.error("license", f"there is no file for {pattern!r}. Paths start at plugins/{self.name}/")
            result.append((table, some))
        return result

    def is_code(self, name):
        last, suffix = PurePosixPath(name).name, PurePosixPath(name).suffix.lower()
        if suffix == ".svg":
            return SVG_CODE.search(self.files[name].decode("utf-8", "replace")) is not None
        if last in ("entry.toml", "pack.toml", "README.md") or LICENSE_NAME.fullmatch(last) or \
                name.startswith("LICENSES/"):
            return False
        return suffix not in ARTWORK_FILES | FONT_FILES

    def check_licenses(self):
        entry = self.entry
        art, parts = self.covered(entry["artwork"]), self.covered(entry["parts"])
        for table, names in art:
            self.check_artwork(table, names)
        for table, _ in parts:
            self.check_code_license(table["license"], "[[parts]] ")
        named = {name for _, names in art + parts for name in names}
        payload = common.payload_name(entry)
        own = [n for n in self.files if n not in named and
               (n == entry["preview"] or payload and n.startswith(payload + "/"))]
        needs = not payload or any(
            self.is_code(n) or PurePosixPath(n).suffix.lower() in ARTWORK_FILES | FONT_FILES
            for n in own if n != entry["preview"])
        if not entry.get("license"):
            if needs:
                self.error("license", "needs license, the SPDX id of an open source license for the code, "
                                      "such as MIT")
            return
        if not self.check_code_license(entry["license"], "") or not payload:
            return
        texts = {n: self.files[n].decode("utf-8", "replace") for n in self.files
                 if LICENSE_NAME.fullmatch(PurePosixPath(n).name) or "LICENSES/" in n}
        if payload and not any(n.startswith(payload + "/") for n in texts):
            self.error("license", f"put a file LICENSE with the full text into {payload}/, so that it goes "
                                  "along when somebody installs it", payload)
        if texts:
            for expression in {entry["license"], *(t["license"] for t in entry["parts"])}:
                try:
                    for level, message in licenses.compare_text(expression, texts.values()):
                        self.add(level, "license", message, "entry.toml")
                except licenses.LicenseError:
                    pass  # Already said

    def check_code_license(self, expression, where):
        try:
            licenses.check_code(expression)
            return True
        except licenses.LicenseError as error:
            self.error("license", f"{where}{error}")
            return False

    def check_artwork(self, table, names):
        expression = table["license"]
        try:
            licenses.check_artwork(expression)
        except licenses.LicenseError as error:
            return self.error("license", f"[[artwork]] {error}")
        for name in sorted(names):
            suffix = PurePosixPath(name).suffix.lower()
            if suffix in FONT_FILES:
                try:
                    licenses.check_code(expression)
                except licenses.LicenseError:
                    self.error("license", "is a font. Fonts need a license that the OSI has approved, "
                                          "such as OFL-1.1", name)
            elif self.is_code(name) and suffix in {".json", ".toml"}:
                self.look("license", "is in [[artwork]]. Is it only data of the pictures or sounds?", name)
            elif self.is_code(name):
                self.error("license", "is code, so it cannot be in [[artwork]]. Code needs a license that "
                                      "the OSI has approved", name)
        if any(self.is_code(n) for n in self.files):
            text = " ".join(self.files[n].decode("utf-8", "replace") for n in self.files if self.is_code(n))
            if re.search(r"(?i)<svg|data:(?:image|audio)/", text):
                self.look("license", "the code has pictures inside, and there is artwork with its own license. "
                                     "Which one do they have?")
        if not licenses.needs_credit(expression):
            return None
        missing = [k for k in ("author", "source", "license_url") if not table.get(k)]
        if "changed" not in table:
            missing.append("changed (true or false)")
        if missing:
            self.error("credit", f"{expression} needs the credit. [[artwork]] is missing {', '.join(missing)}")
        for key in ("source", "license_url"):
            if table.get(key):
                self.check_address(key, table[key])
        if re.search(r"[<>|`\[\]\n\r]|https?:|@", table.get("author", "") + table.get("changes", "")):
            self.error("credit", "author and changes are plain text, without addresses and < > | ` [ ] @")
        address = [licenses.address_of(i) for i in licenses.ids(licenses.split(expression)) if i.startswith("CC-BY")]
        if table.get("license_url") and not any(table["license_url"].startswith(a.rstrip("/")) for a in address):
            self.error("credit", f"license_url has to be {address[0]}")
        if licenses.forbids_changes(expression) and table.get("changed"):
            if table.get("own_work"):
                self.look("credit", f"{expression} and changed, and the sender says it is their own work. Is it?")
            else:
                self.error("credit", f"{expression} does not allow to share changed versions of somebody "
                                     "else's work. Use the original, or other pictures")
        if licenses.is_noncommercial(expression):
            self.look("license", f"{expression} is not for commercial use. The catalogue says so")
        return None

    # What it uses

    def check_uses(self, manifest):
        entry = self.entry
        is_page = entry["kind"] in ("html", "custom")
        payload = common.payload_name(entry)
        if not payload:
            return
        declared = common.host_names(entry)
        permissions = set(map(str, common.permission_names(entry)))
        used_hosts, used = set(), set()
        for name, data in self.files.items():
            suffix = PurePosixPath(name).suffix.lower()
            last = PurePosixPath(name).name
            if not name.startswith(payload + "/") or suffix in WORDS or LICENSE_NAME.fullmatch(last) or \
                    last in ABOUT_FILES or last == "package-lock.json" or suffix in (ARTWORK_FILES | FONT_FILES) - {".svg"}:
                continue
            text = data.decode("utf-8", "replace")
            for number, line in enumerate(text.splitlines(), 1):
                # The name of a format, which nobody opens
                line = re.sub(r"https?://www\.w3\.org/(?:\d{4}/[\w/-]+|TR/[\w/.-]+)", "", line)
                for host in rules.ADDRESS.findall(line):
                    used_hosts.add(host.lower())
                    if not any(covers(d, host) for d in declared):
                        self.error("host", f"has an address of {host}, but entry.toml does not name it in "
                                           "[[permissions]] or [[hosts]]", name, line=number)
                for host in rules.QUOTED_HOST.findall(line):
                    if not any(covers(d, host) for d in declared):
                        self.look("host", f"{host} looks like a server that entry.toml does not name", name,
                                  line=number)
                    used_hosts.add(host.lower())
                if is_page:
                    for pattern, permission in USES:
                        for match in pattern.finditer(line):
                            group = match[1] if pattern.groups else ""
                            used.add(group if permission is None else
                                     permission + group if permission == "plugin:" else permission)
        for host in declared:
            if not any(covers(host, h) for h in used_hosts):
                self.look("host", f"names {host}, but no file has its address")
        if is_page:
            for name in sorted(used - permissions):
                self.look("permission", f"the code uses {name}, but does not ask for the permission")
            for name in sorted(p for p in permissions - used if not p.startswith("network:")):
                self.look("permission", f"asks for {name}, but the code does not seem to use it")
        if entry["kind"] == "native":
            self.look("native", "is a program with all rights of the user. Read all of it")


def media_type(data):
    for start, suffix in [(b"\x89PNG\r\n\x1a\n", ".png"), (b"\xff\xd8\xff", ".jpg"), (b"GIF87a", ".gif"),
                          (b"GIF89a", ".gif"), (b"OggS", ".ogg"), (b"fLaC", ".flac"), (b"ID3", ".mp3"),
                          (b"wOFF", ".woff"), (b"wOF2", ".woff2"), (b"OTTO", ".otf"),
                          (b"\x00\x01\x00\x00", ".ttf")]:
        if data.startswith(start):
            return suffix
    if data[:4] == b"RIFF":
        return {b"WEBP": ".webp", b"WAVE": ".wav"}.get(data[8:12], "")
    if len(data) > 2 and data[0] == 0xFF and data[1] & 0xE6 == 0xE2:
        return ".mp3"
    return ""


def png_end(data):
    place = 8
    while place + 12 <= len(data):
        size, kind = struct.unpack(">I4s", data[place:place + 8])
        place += 12 + size
        if kind == b"IEND":
            return place
    return -1


def is_server(server):
    host, _, port = server.partition(":")
    labels = host.removeprefix("*.").split(".")
    return len(host) <= 253 and all(re.fullmatch(r"[A-Za-z0-9-]+", label) for label in labels) and \
        (":" not in server or port.isascii() and port.isdigit() and 0 < int(port) < 65536)


def is_permission(name):
    kind, _, rest = name.partition(":")
    return name in common.PERMISSIONS or (kind == "network" and is_server(rest)) or \
        (kind == "plugin" and re.fullmatch(r"[A-Za-z0-9._-]{1,200}", rest) is not None)


def covers(declared, host):
    declared, host = declared.lower(), host.lower()
    if ":" not in declared:
        host = host.partition(":")[0]
    if declared.startswith("*."):
        return host.endswith(declared[1:])
    return host == declared


def is_source(address):
    hosts = "|".join(map(re.escape, LINK_HOSTS))
    return re.fullmatch(rf"https://(?:{hosts})/(?!\.)[\w.-]+/(?!\.)[\w.-]+", address) is not None


def is_release(address, source):
    if not is_source(source):
        return False
    middle = "/-/releases/" if source.startswith("https://gitlab.com/") else "/releases/download/"
    rest = address.removeprefix(source + middle)
    return rest != address and ".." not in rest and re.fullmatch(r"[\w.+-]+(?:/[\w.+-]+){1,3}", rest) is not None


def check_plugin(root, name, exceptions=()):
    check = Check(root, name)
    check.run()
    return allow(check, exceptions)


def allow(check, exceptions):
    """The owner can let an error pass, for exactly one file with exactly this content."""
    result = []
    for finding in check.findings:
        path = finding.path.removeprefix(f"plugins/{check.name}/")
        for one in exceptions:
            if (one.get("id"), one.get("rule"), one.get("path")) == (check.name, finding.rule, path) and \
                    one.get("sha256") == hashlib.sha256(check.files.get(path, b"")).hexdigest():
                finding = dataclasses.replace(finding, level="look", message=f"{finding.message}. "
                                              f"The owner allowed it: {one.get('why', '')}")
        result.append(finding)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ids", nargs="*", help="only these plugins")
    parser.add_argument("--root", default=common.HERE, type=Path, help="the folder with plugins/")
    results.add_options(parser)
    options = parser.parse_args()
    names = common.plugin_ids(options.root)
    if unknown := sorted(set(options.ids) - set(names)):
        sys.exit(f"There is no plugins/{clean(unknown[0])}")
    exceptions = common.read_toml(common.HERE / "reviews.toml")[0].get("exceptions", [])
    findings = [f for name in options.ids or names for f in check_plugin(options.root, name, exceptions)]
    return results.report("Rules", findings, options, f"{len(options.ids or names)} checked")


if __name__ == "__main__":
    sys.exit(main())
