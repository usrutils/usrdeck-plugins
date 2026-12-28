# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Makes small plugins in a temporary folder. Nothing bad in here does anything: the parts are only
text, are put together when a test runs, and are never started."""

import shutil
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
MIT = (HERE / "LICENSE").read_text(encoding="utf-8")
TERMS = "2026-12-28"

ENTRY = {
    "id": "sample", "name": "Sample", "kind": "html", "author": "mia", "version": "1.0",
    "description": "Shows a word.", "license": "MIT", "category": "fun", "tags": ["word"],
    "platforms": ["linux"], "usrdeck": "1-rw", "preview": "preview.png", "listing": "MIT", "terms": TERMS,
}
WIDGET = {"name": "Sample", "version": "1.0", "places": ["key"]}
NATIVE = {"name": "Sample", "version": "1.0", "command": ["python3", "main.py"]}
PAGE = "<!doctype html>\n<p id=\"word\">Hello</p>\n<script src=\"main.js\"></script>\n"


def png(more=b""):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0\0\0\0")) + chunk(b"IEND", b"") + more)


def value(some):
    if isinstance(some, bool):
        return "true" if some else "false"
    if isinstance(some, str):
        return '"' + some.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
    if isinstance(some, dict):
        return "{ " + ", ".join(f"{k} = {value(v)}" for k, v in some.items()) + " }"
    if isinstance(some, list):
        return "[" + ", ".join(map(value, some)) + "]"
    return str(some)


def toml(table):
    return "\n".join(f"{key} = {value(v)}" for key, v in table.items() if v is not None) + "\n"


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)

    def write(self, files, root=None):
        for name, content in files.items():
            path = (root or self.root) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content if isinstance(content, bytes) else content.encode())

    def empty(self, name="sample", root=None):
        shutil.rmtree((root or self.root) / "plugins" / name, ignore_errors=True)

    def html(self, at="sample", root=None, files=None, wants=None, **entry):
        """A good widget, with some keys or files changed. None takes a file or key away."""
        entry = {**ENTRY, "id": at, **entry}
        folder = f"{at}.usrdeckweb"
        all_files = {
            "entry.toml": toml(entry), "preview.png": png(),
            f"{folder}/widget.toml": toml({**WIDGET, "name": entry["name"], "version": entry["version"],
                                           "wants": wants}),
            f"{folder}/index.html": PAGE, f"{folder}/main.js": "console.log('Hello');\n",
            f"{folder}/LICENSE": MIT, **(files or {}),
        }
        self.empty(at, root)
        self.write({f"plugins/{at}/{k}": v for k, v in all_files.items() if v is not None}, root)

    def native(self, code="print('Hello')\n", files=None, manifest=None, **entry):
        entry = {**ENTRY, "kind": "native", "needs": ["python3"], **entry}
        folder = "sample.usrdeck"
        all_files = {
            "entry.toml": toml(entry), "preview.png": png(),
            f"{folder}/plugin.toml": toml({**NATIVE, **(manifest or {})}),
            f"{folder}/main.py": code, f"{folder}/LICENSE": MIT, **(files or {}),
        }
        self.empty()
        self.write({f"plugins/sample/{k}": v for k, v in all_files.items() if v is not None})

    def included(self, at="weather", root=None, files=None, **entry):
        """A plugin that is a part of usrdeck."""
        entry = {**ENTRY, "id": at, "kind": "included", "name": "Weather", "license": "EUPL-1.2", "version": "1-rw",
                 "source": f"https://github.com/usrutils/usrdeck/tree/{'a' * 64}/crates/{at}",
                 "homepage": f"https://deck.usrutils.org/guide/{at}/", **entry}
        self.empty(at, root)
        self.write({f"plugins/{at}/{k}": v for k, v in
                    {"entry.toml": toml(entry), "preview.png": png(), **(files or {})}.items()}, root)

    def icons(self, files=None, **entry):
        entry = {**ENTRY, "kind": "icons", "license": None, **entry}
        all_files = {
            "entry.toml": toml(entry), "preview.png": png(), "sample/pack.toml": toml({"name": "Sample"}),
            "sample/star.svg": '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0h1v1z"/></svg>\n',
            **(files or {}),
        }
        self.empty()
        self.write({f"plugins/sample/{k}": v for k, v in all_files.items() if v is not None})
