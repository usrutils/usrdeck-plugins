# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

import os
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "tools")]

import check  # noqa: E402
import common  # noqa: E402
from samples import HERE, PAGE, Case, png  # noqa: E402

CREDIT = {"author": "Mia", "source": "https://example.org/art", "changed": False}


def by(version):
    return f"https://creativecommons.org/licenses/{version}/"


class CheckCase(Case):
    def found(self, level=None):
        return {f.rule for f in check.check_plugin(self.root, "sample") if level in (None, f.level)}

    def errors(self):
        return [f"{f.path}: {f.message}" for f in check.check_plugin(self.root, "sample") if f.level == "error"]

    def assertGood(self):
        self.assertEqual(self.errors(), [])

    def assertError(self, rule):
        self.assertIn(rule, self.found("error"))


class Good(CheckCase):
    def test_all_kinds(self):
        for make in (self.html, self.native):
            with self.subTest(make.__name__):
                self.setUp()
                make()
                self.assertGood()

    def test_ours(self):
        for name in common.plugin_ids(HERE):
            self.assertEqual([f for f in check.check_plugin(HERE, name) if f.level == "error"], [])

    def test_custom(self):
        self.html(kind="custom", files={"sample.usrdeckweb/" + n: None for n in
                                        ("widget.toml", "index.html", "main.js", "LICENSE")}
                  | {"sample.custom/main.js": "usrdeck.done();\n", "sample.custom/LICENSE": (HERE / "LICENSE").read_text()})
        self.assertGood()

    def test_a_link(self):
        source = "https://github.com/mia/sample"
        link = {"source": source, "commit": "a" * 40, "sha256": "b" * 64,
                "file": f"{source}/releases/download/v1.0/sample.zip"}
        gone = {"sample.usrdeckweb/" + n: None for n in ("widget.toml", "index.html", "main.js", "LICENSE")}
        self.html(kind="compiled", files=gone, linked=link)
        self.assertGood()
        for key, bad in (("commit", "main"), ("sha256", "b"), ("file", "https://example.org/sample.zip"),
                         ("file", "https://github.com/eve/sample/releases/download/v1/x.zip"),
                         ("source", "http://github.com/mia/sample")):
            with self.subTest(key):
                self.html(kind="compiled", files=gone, linked={**link, key: bad})
                self.assertError("link")


class Sections(CheckCase):
    def test_sections(self):
        action = {"id": "a", "name": "A", "places": ["key"], "section": "one"}
        section = {"id": "one", "title": "One"}
        for sections, actions, is_good in (
                ([section], [action], True), ([{**section, "icon": "ph-bold:dice-five"}], [action], True),
                ([], [action], False), ([{"id": "one"}], [action], False), ([{**section, "title": "x" * 41}], [action], False),
                ([{**section, "id": f"s{n}"} for n in range(9)], [], False), ("one", [action], False)):
            with self.subTest(str(sections)):
                self.native(manifest={"sections": sections, "actions": actions})
                self.assertEqual("manifest" not in self.found("error"), is_good)
                self.assertIn("manifest", self.found("look"))


class Included(CheckCase):
    def errors_of(self, name="weather"):
        return {f.rule for f in check.check_plugin(self.root, name) if f.level == "error"}

    def test_it_is_good(self):
        self.included(hosts=[{"name": "api.example.org", "why": "Gets it"}, {"name": "*", "why": "Covers"}])
        self.assertEqual(self.errors_of(), set())

    def test_what_is_wrong_is_found(self):
        usrdeck = "https://github.com/usrutils/usrdeck/tree/"
        for change, rule in [
            ({"source": f"{usrdeck}main/crates/weather"}, "entry"), ({"source": None}, "entry"),
            ({"source": f"https://github.com/eve/usrdeck/tree/{'a' * 40}/crates/weather"}, "entry"),
            ({"homepage": "https://example.org/guide/weather/"}, "entry"), ({"homepage": None}, "entry"),
            ({"version": "1.0"}, "entry"), ({"license": None}, "license"), ({"license": "CC-BY-4.0"}, "license"),
            ({"permissions": [{"name": "system", "why": "x"}]}, "entry"), ({"linked": {"file": "x"}}, "entry"),
            ({"files": {"weather.usrdeck/plugin.toml": "name = 'x'"}}, "folder"), ({"files": {"main.py": "1"}}, "folder"),
        ]:
            with self.subTest(str(change)):
                self.included(**change)
                self.assertIn(rule, self.errors_of())

    def test_the_ids_belong_together(self):
        self.included("sample")
        self.assertIn("id", self.errors_of("sample"))
        self.html("weather")
        self.assertIn("id", self.errors_of())

    def test_only_here_a_server_can_be_open(self):
        self.html(hosts=[{"name": "*", "why": "x"}])
        self.assertError("host")


class Entry(CheckCase):
    def test_a_name_is_not_only_the_name_of_another_product(self):
        self.html(name="Spotify")
        self.assertError("brand")
        self.html(name="Controls for Spotify")
        self.assertNotIn("brand", self.found("error"))
        self.assertIn("brand", self.found("look"))

    def test_what_is_wrong_is_found(self):
        for change, rule in [
            ({"name": None}, "entry"), ({"kind": "exe"}, "entry"), ({"author": "@mia x"}, "entry"),
            ({"version": "new"}, "entry"), ({"platforms": ["macos"]}, "entry"), ({"colour": "red"}, "entry"),
            ({"usrdeck": "3"}, "entry"), ({"description": "<img src=x>"}, "entry"),
            ({"description": "See https://example.org"}, "entry"), ({"category": "best"}, "entry"),
            ({"preview": "../other/preview.png"}, "preview"), ({"preview": "preview.gif"}, "preview"),
            ({"homepage": "javascript:alert(1)"}, "entry"), ({"description": "Write to mia@" + "example.org"}, "personal"),
            ({"listing": None}, "entry"), ({"listing": "CC0-1.0"}, "terms"), ({"terms": None}, "entry"),
            ({"terms": "yes"}, "terms"), ({"permissions": [{"name": "root", "why": "x"}]}, "permission"),
            ({"permissions": [{"name": "system"}]}, "entry"), ({"tags": "fun"}, "entry"), ({"tags": ["A B"]}, "entry"),
        ]:
            with self.subTest(str(change)):
                self.html(**change)
                self.assertError(rule)

    def test_the_id_is_the_folder(self):
        self.html()
        self.html(files={"entry.toml": (self.root / "plugins/sample/entry.toml").read_text()
                         .replace('id = "sample"', 'id = "other"')})
        self.assertError("id")

    def test_ids_of_usrdeck_are_taken(self):
        self.html(at="spotify")
        self.assertIn("id", {f.rule for f in check.check_plugin(self.root, "spotify")})

    def test_broken_toml(self):
        self.html(files={"entry.toml": "id = "})
        self.assertError("entry")

    def test_brands_are_for_a_person(self):
        self.html()
        self.assertNotIn("brand", self.found())
        self.html(name="Spotify official")
        self.assertIn("brand", self.found("look"))
        self.assertNotIn("brand", self.found("error"))


class Permissions(CheckCase):
    def test_the_manifest_and_the_entry_say_the_same(self):
        self.html(wants=["system"])
        self.assertError("permission")
        self.html(permissions=[{"name": "system", "why": "Shows the load"}])
        self.assertError("permission")
        self.html(wants=["system"], permissions=[{"name": "system", "why": "Shows the load"}])
        self.assertGood()

    def test_hosts(self):
        code = {"sample.usrdeckweb/main.js": "usrdeck.fetch('https://api.example.org/x');\n"}
        self.html(files=code)
        self.assertError("host")
        for name in ("network:api.example.org", "network:*.example.org"):
            self.html(files=code, wants=[name], permissions=[{"name": name, "why": "The words"}])
            self.assertGood()
        name = "network:example.org"
        self.html(files=code, wants=[name], permissions=[{"name": name, "why": "The words"}])
        self.assertError("host")

    def test_what_a_page_uses(self):
        self.html(files={"sample.usrdeckweb/main.js": "usrdeck.run('ls');\n"})
        self.assertIn("permission", self.found("look"))


class Files(CheckCase):
    def test_no_programs_and_archives(self):
        for name, data in [("tool", b"\x7fELF" + bytes(20)), ("tool.png", b"MZ" + bytes(20)),
                           ("a.txt", b"PK\x03\x04" + bytes(9)), ("lib.so", b"text"), ("x.dat", bytes(300)),
                           ("a.png", png(b"PK\x03\x04more")), ("a.jpg", png()), ("b.tar.gz", b"\x1f\x8b\x08"),
                           ("t.txt", bytes(257) + b"ustar" + bytes(9))]:
            with self.subTest(name):
                self.setUp()
                self.html(files={f"sample.usrdeckweb/{name}": data})
                self.assertError("binary")

    def test_no_links(self):
        self.html()
        os.symlink("/etc/hostname", self.root / "plugins/sample/sample.usrdeckweb/notes.txt")
        self.assertError("link")

    def test_a_linked_folder_is_not_opened(self):
        self.html()
        os.symlink("/etc", self.root / "plugins/sample/sample.usrdeckweb/more")
        self.assertError("link")
        self.assertFalse([f for f in check.check_plugin(self.root, "sample") if "more/" in f.path])

    def test_names(self):
        for name in (".gitattributes", "con.js", "a\u202etxt.js", ".bandit", "osv-scanner.toml", "MAIN.js"):
            with self.subTest(name):
                self.setUp()
                self.html(files={f"sample.usrdeckweb/{name}": "x\n"})
                self.assertError("name")

    def test_an_empty_folder_is_another_repository(self):
        self.html()
        (self.root / "plugins/sample/sample.usrdeckweb/lib").mkdir()
        self.assertError("folder")

    def test_size(self):
        self.html(files={"sample.usrdeckweb/a.png": png(bytes(1_100_000))})
        self.assertError("size")

    def test_files_beside_the_folder(self):
        self.html(files={"install.py": "print()\n"})
        self.assertError("folder")


class Code(CheckCase):
    def test_signs_in_python(self):
        for rule, code in [
            ("runs-text", "ev" + "al(text)"), ("runs-text", "ex" + "ec(open('a').read())"),
            ("downloads-and-runs", "'cu" + "rl https://example.org/a | sh'"), ("destroys", "'rm -r" + "f ~'"),
            ("destroys", "'rm -r" + "f /'"), ("autostart", "'~/.config/auto" + "start/a.desktop'"),
            ("autostart", "open(home + '/.bash" + "rc', 'a')"),
            ("autostart", r"'Software\\Microsoft\\Windows\\CurrentVer" + r"sion\\Run'"),
            ("reads-secrets", "home / '.ss" + "h/config'"), ("reads-secrets", "'Login Da" + "ta'"),
            ("mines", "'strat" + "um+tcp://pool:1'"), ("wants-admin", "['su" + "do ', 'x']"),
            ("installs", "['pip', 'inst" + "all', 'x']"), ("turns-off-protection", "get(u, verify=Fal" + "se)"),
            ("sends-away", "'https://discord.com/api/web" + "hooks/1/x'"),
            ("blob", "data = '" + "QUJD" * 80 + "'"), ("blob", "b'" + r"\x90" * 40 + "'"),
            ("long-line", "x = [" + "'a b', " * 300 + "]"), ("hidden-text", "a = 'x\u202ey'"),
            ("hidden-text", "a = 'x\u200by'"), ("hidden-text", "a = '\U000e0041\U000e0042'"),
            ("hidden-text", "a = '\ufe01\ufe02\ufe03'"),
            ("secret", "t = 'gh" + "p_" + "a1" * 18 + "'"), ("secret", "'-----BEGIN PRIV" + "ATE KEY-----'"),
        ]:
            with self.subTest(code[:40]):
                self.native(code + "\n")
                self.assertError(rule)

    def test_signs_for_a_person(self):
        for rule, code in [
            ("starts-programs", "import subprocess"), ("uses-a-shell", "run(x, shell=True)"),
            ("deletes", "shutil.rmtree(folder)"), ("decodes", "base64.b64decode(x)"),
            ("watches", "import pynput"), ("hides-names", "getattr(os, 'sys' + 'tem')(x)"),
            ("host", "connect('api.example.org')"), ("hidden-text", "p\u0430ssword = 1"),
        ]:
            with self.subTest(code):
                self.native(code + "\n")
                self.assertIn(rule, self.found("look"))
                self.assertGood()

    def test_signs_in_pages(self):
        for rule, code in [
            ("runs-text", "new Func" + "tion(text)()"), ("runs-text", "setTime" + "out('go()', 1)"),
            ("packed", "var _0x" + "3fa2b1 = 1"),
        ]:
            with self.subTest(code):
                self.html(files={"sample.usrdeckweb/main.js": code + "\n"})
                self.assertError(rule)
        self.html(files={"sample.usrdeckweb/index.html": PAGE + '<script src="https://example.org/a.js"></script>\n'})
        self.assertError("loads-code")

    def test_usual_code_is_fine(self):
        self.native("import json, re\nmatch = re.compile('a').match('a')\nprofile = settings.profile\n"
                    "for item in items:\n    draw(item)\n")
        self.assertGood()
        self.assertEqual(self.found("look"), {"native"})
        self.html(files={"sample.usrdeckweb/main.js": "const m = /a/.exec(text);\nsetTimeout(draw, 10);\n"})
        self.assertEqual(self.found(), set())

    def test_a_secret_is_never_shown(self):
        secret = "gh" + "p_" + "a1" * 18
        self.native(f"t = '{secret}'\n")
        for finding in check.check_plugin(self.root, "sample"):
            self.assertNotIn(secret, finding.message + finding.excerpt)

    def test_words_may_talk_about_it(self):
        self.html(files={"README.md": "Never use ev" + "al(text).\n"})
        self.assertGood()

    def test_dependencies_are_pinned(self):
        self.native(files={"sample.usrdeck/requirements.txt": "requests>=2\n"})
        self.assertError("dependency")
        self.native(files={"sample.usrdeck/requirements.txt": "# why\nrequests==2.32.0\n"})
        self.assertGood()
        self.native(files={"sample.usrdeck/requirements.txt": None,
                           "sample.usrdeck/package.json": '{"scripts": {"postinstall": "x"}}'})
        self.assertError("dependency")

    def test_the_command(self):
        for command in (["./gone"], ["../../x"], ["node", "main.js"], "python3 main.py", []):
            with self.subTest(str(command)):
                self.native(manifest={"command": command})
                self.assertError("manifest")

    def test_the_owner_can_allow_one_file(self):
        import hashlib
        code = "data = '" + "QUJD" * 80 + "'\n"
        self.native(code)
        one = {"id": "sample", "rule": "blob", "path": "sample.usrdeck/main.py", "why": "A table",
               "sha256": hashlib.sha256(code.encode()).hexdigest()}
        levels = {f.level for f in check.check_plugin(self.root, "sample", [one]) if f.rule == "blob"}
        self.assertEqual(levels, {"look"})
        self.native(code + "\n")
        levels = {f.level for f in check.check_plugin(self.root, "sample", [one]) if f.rule == "blob"}
        self.assertIn("error", levels)


class Licenses(CheckCase):
    def test_missing(self):
        self.html(license=None)
        self.assertError("license")
        self.html(files={"sample.usrdeckweb/LICENSE": None})
        self.assertError("license")

    def test_wrong_text(self):
        self.html(license="Apache-2.0")
        self.assertError("license")
        self.html(files={"sample.usrdeckweb/LICENSE": "Do what you like.\n"})
        self.assertError("license")

    def test_unknown_text_is_for_a_person(self):
        self.html(license="NCSA")
        self.assertIn("license", self.found("look"))
        self.assertGood()

    def test_code_needs_an_approved_license(self):
        for bad in ("CC0-1.0", "CC-BY-NC-4.0", "BUSL-1.1", "MIT AND SSPL-1.0"):
            self.html(license=bad)
            self.assertError("license")
        self.html(license="MIT OR BUSL-1.1")
        self.assertGood()

    def test_code_cannot_hide_in_artwork(self):
        credit = {**CREDIT, "license_url": by("by-nc/4.0")}
        self.html(artwork=[{"license": "CC-BY-NC-4.0", "files": ["*"], **credit}])
        self.assertError("license")
        self.icons(files={"sample/star.svg": "<svg><script>1</script></svg>"},
                   artwork=[{"license": "CC0-1.0", "files": ["sample/*", "preview.png"]}])
        self.assertError("license")

    def test_an_icon_pack(self):
        files = ["sample/*.svg", "preview.png"]
        self.icons(artwork=[{"license": "CC0-1.0", "files": files}])
        self.assertGood()
        self.icons()
        self.assertError("license")

    def test_credit(self):
        files = ["sample/*.svg", "preview.png"]
        self.icons(artwork=[{"license": "CC-BY-4.0", "files": files}])
        self.assertError("credit")
        self.icons(artwork=[{"license": "CC-BY-NC-4.0", "files": files, **CREDIT, "license_url": by("by-nc/4.0")}])
        self.assertGood()
        self.icons(artwork=[{"license": "CC-BY-NC-4.0", "files": files, **CREDIT, "license_url": by("by/4.0")}])
        self.assertError("credit")

    def test_changed_work_without_the_right_to_change_it(self):
        art = {"license": "CC-BY-ND-4.0", "files": ["sample/*.svg", "preview.png"], **CREDIT,
               "license_url": by("by-nd/4.0")}
        self.icons(artwork=[art])
        self.assertGood()
        self.icons(artwork=[{**art, "changed": True}])
        self.assertError("credit")
        self.icons(artwork=[{**art, "changed": True, "own_work": True}])
        self.assertGood()
        self.assertIn("credit", self.found("look"))

    def test_other_code_inside(self):
        part = {"files": ["sample.usrdeckweb/lib.js"], "author": "Eve", "source": "https://example.org/lib"}
        lib = {"sample.usrdeckweb/lib.js": "let a;\n"}
        self.html(files=lib, parts=[{**part, "license": "BUSL-1.1"}])
        self.assertError("license")
        self.html(files=lib, parts=[{**part, "license": "MIT"}])
        self.assertGood()

    def test_a_font_needs_an_approved_license(self):
        font = {"sample.usrdeckweb/a.woff2": b"wOF2" + bytes(20)}
        credit = {**CREDIT, "license_url": by("by/4.0")}
        self.html(files=font, artwork=[{"license": "CC-BY-4.0", "files": ["*.woff2"], **credit}])
        self.assertError("license")


class Output(unittest.TestCase):
    def test_texts_of_strangers_stay_texts(self):
        self.assertNotIn("\n", common.clean("a\n::error::x"))
        self.assertNotIn("::", common.clean("::add-mask::x"))
        self.assertNotIn("##[", common.clean("##[command]x"))
        shown = common.markdown("<img src=x> [a](https://x.org) @mia | `b` www.x.org")
        for bad in ("<img", "[a]", "https://", " @mia", "|", "`", "www."):
            self.assertNotIn(bad, shown)


if __name__ == "__main__":
    unittest.main()
