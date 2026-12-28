# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

import hashlib
import json
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "tools")]

import linked  # noqa: E402
import scans  # noqa: E402
from samples import MIT, Case  # noqa: E402

SOURCE = "https://github.com/mia/sample"


class Reports(Case):
    def read(self, tool, content, code=0):
        path = self.root / "report"
        path.write_text(content if isinstance(content, str) else json.dumps(content))
        return scans.read(tool, path, "sent", code)

    def test_clamav(self):
        # The test word that every scanner knows. It is put together here so that no file has it.
        name = "Eicar-Test" + "-Signature"
        found = self.read("clamav", f"sent/plugins/sample/a: b.js: {name} FOUND\nlinked/x\n", 1)
        self.assertEqual([(f.path, f.level) for f in found], [("plugins/sample/a: b.js", "error")])
        self.assertEqual(scans.short("linked/sample.data", "linked"), "plugins/sample/entry.toml")

    def test_a_scan_that_did_not_work_is_never_good(self):
        for tool, content, code in (("clamav", "", 2), ("clamav", "", 1), ("bandit", "", 0), ("codeql", "", 0),
                                    ("gitleaks", "[]", 126), ("osv", "{}", 127)):
            with self.subTest(tool), self.assertRaises((ValueError, KeyError)):
                self.read(tool, content, code)

    def test_gitleaks_never_shows_the_secret(self):
        found = self.read("gitleaks", [{"File": "sent/plugins/sample/a.js", "StartLine": 3, "RuleID": "generic",
                                        "Secret": "hidden words", "Match": "hidden words"}])
        self.assertEqual((found[0].path, found[0].line), ("plugins/sample/a.js", 3))
        self.assertNotIn("hidden words", str(found))

    def test_osv(self):
        path = str(Path("sent").resolve() / "plugins/sample/package-lock.json")
        found = self.read("osv", {"results": [{"source": {"path": path}, "packages": [
            {"package": {"name": "left", "version": "1.0"}, "vulnerabilities": [{"id": "GHSA-1"}]}]}]}, 1)
        self.assertEqual((found[0].path, found[0].rule), ("plugins/sample/package-lock.json", "dependency"))
        self.assertEqual(self.read("osv", "", 128), [])

    def test_bandit_and_codeql_are_for_a_person(self):
        found = self.read("bandit", {"errors": [], "results": [
            {"test_id": "B602", "filename": "sent/plugins/sample/a.py", "line_number": 2, "issue_text": "shell"}]})
        found += self.read("codeql", {"runs": [{"results": [{"ruleId": "js/x", "message": {"text": "bad"}, "locations": [
            {"physicalLocation": {"artifactLocation": {"uri": "sample/a.js"}, "region": {"startLine": 4}}}]}]}]})
        self.assertEqual([(f.level, f.path) for f in found],
                         [("look", "plugins/sample/a.py"), ("look", "plugins/sample/a.js")])


class Addresses(unittest.TestCase):
    def test_only_known_servers(self):
        public = [(socket.AF_INET, 0, 0, "", ("140.82.121.3", 443))]
        linked.check_address("https://github.com/a", lambda *a, **k: public)
        for bad in ("http://github.com/a", "https://example.org/a", "https://github.com:22/a", "file:///etc/passwd",
                    "https://github.com" + "@example.org/", "https://me" + "@github.com/"):
            with self.subTest(bad), self.assertRaises(linked.Refused):
                linked.check_address(bad, lambda *a, **k: public)

    def test_no_private_address(self):
        for where in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "fd00::1"):
            with self.subTest(where), self.assertRaises(linked.Refused):
                linked.check_address("https://github.com/a", lambda *a, **k: [(0, 0, 0, "", (where, 443))])


class LinkedFiles(unittest.TestCase):
    data = b"\x7fELF, but only as text"

    def look(self, checksum=None, license_text=MIT, file=None):
        entry = {"kind": "compiled", "license": "MIT", "linked": {
            "source": SOURCE, "commit": "a" * 40, "file": f"{SOURCE}/releases/download/v1/a.zip",
            "sha256": checksum or hashlib.sha256(self.data).hexdigest()}}

        def fetch(address, most, write):
            if "/releases/" in address:
                if isinstance(file, Exception):
                    raise file
                return write(self.data)
            if address.endswith("/LICENSE") and license_text:
                return write(license_text.encode())
            raise linked.Gone
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(linked, "fetch", fetch):
            found = linked.look_at("sample", entry, Path(folder))
            self.assertLessEqual({p.name for p in Path(folder).iterdir()}, {"sample.data"})
        return [f.rule for f in found]

    def test_good(self):
        self.assertEqual(self.look(), [])

    def test_changed_gone_or_out_of_reach(self):
        self.assertEqual(self.look(checksum="0" * 64), ["link"])
        self.assertEqual(self.look(file=linked.Gone()), ["link"])
        self.assertEqual(self.look(file=linked.Refused("is too large")), ["link"])
        self.assertEqual(self.look(file=TimeoutError()), ["unreachable"])

    def test_the_license_of_the_source(self):
        self.assertEqual(self.look(license_text=None), ["license"])
        self.assertEqual(self.look(license_text="All mine."), ["license"])


if __name__ == "__main__":
    unittest.main()
