# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "tools")]

import licenses  # noqa: E402
from samples import MIT  # noqa: E402


class Expressions(unittest.TestCase):
    def test_approved(self):
        for good in ("MIT", "EUPL-1.2", "GPL-3.0-only", "GPL-3.0-or-later", "0BSD", "MIT AND Apache-2.0",
                     "(MIT OR ISC) AND Zlib"):
            licenses.check_code(good)

    def test_with_or_one_is_enough_with_and_all_are_needed(self):
        licenses.check_code("MIT OR BUSL-1.1")
        with self.assertRaises(licenses.LicenseError):
            licenses.check_code("MIT AND BUSL-1.1")
        with self.assertRaises(licenses.LicenseError):
            licenses.check_code("MIT AND (BUSL-1.1 OR SSPL-1.0)")

    def test_not_approved(self):
        for bad in ("CC0-1.0", "CC-BY-4.0", "CC-BY-NC-4.0", "BUSL-1.1", "SSPL-1.0", "Elastic-2.0", "", "mit",
                    "GPL-3.0", "GPL-3.0+", "NOASSERTION", "LicenseRef-mine", "MIT OR", "(MIT", "MIT ISC",
                    "GPL-2.0-only WITH Classpath-exception-2.0", "$(id)"):
            with self.subTest(bad), self.assertRaises(licenses.LicenseError):
                licenses.check_code(bad)

    def test_the_message_says_what_to_do(self):
        for bad, words in (("GPL-3.0", "GPL-3.0-only or GPL-3.0-or-later"), ("CC0-1.0", "[[artwork]]"),
                           ("BUSL-1.1", "opensource.org")):
            with self.assertRaises(licenses.LicenseError) as caught:
                licenses.check_code(bad)
            self.assertIn(words, str(caught.exception))

    def test_artwork_can_have_every_creative_commons_license(self):
        for good in ("CC0-1.0", "CC-BY-4.0", "CC-BY-3.0", "CC-BY-SA-4.0", "CC-BY-NC-4.0", "CC-BY-ND-4.0",
                     "CC-BY-NC-SA-3.0", "CC-BY-NC-ND-4.0", "MIT", "OFL-1.1"):
            licenses.check_artwork(good)
        for bad in ("BUSL-1.1", "CC-BY-9.0", "CC-PDM-1.0", "LicenseRef-mine"):
            with self.subTest(bad), self.assertRaises(licenses.LicenseError):
                licenses.check_artwork(bad)

    def test_what_the_letters_mean(self):
        self.assertTrue(licenses.is_noncommercial("CC-BY-NC-ND-4.0"))
        self.assertTrue(licenses.forbids_changes("CC-BY-NC-ND-4.0"))
        self.assertTrue(licenses.is_share_alike("CC-BY-SA-3.0-DE"))
        self.assertFalse(licenses.is_noncommercial("CC-BY-4.0"))
        self.assertFalse(licenses.needs_credit("CC0-1.0"))

    def test_addresses(self):
        self.assertEqual(licenses.address_of("CC-BY-NC-SA-4.0"), "https://creativecommons.org/licenses/by-nc-sa/4.0/")
        self.assertEqual(licenses.address_of("CC-BY-3.0-DE"), "https://creativecommons.org/licenses/by/3.0/de/")

    def test_a_limit_on_code_is_no_open_source(self):
        text = MIT + "\nCommons Clause: you may not sell this."
        self.assertEqual(licenses.compare_text("MIT", [text])[0][0], "error")
        gpl = "GNU General Public License version 3, 29 June 2007, only noncommercially"
        self.assertEqual(licenses.compare_text("GPL-3.0-or-later", [gpl]), [])

    def test_the_list_is_read_from_the_data_of_spdx(self):
        def one(name, osi, old=False):
            return {"licenseId": name, "isOsiApproved": osi, "isDeprecatedLicenseId": old}
        some = licenses.read_spdx({"licenseListVersion": "1", "releaseDate": "2026-01-02T00:00:00Z", "licenses": [
            one("MIT", True), one("GPL-3.0", True, True), one("BUSL-1.1", False), one("CC-BY-4.0", False)]})
        self.assertEqual((some["osi"], some["creative_commons"], some["date"]), (["MIT"], ["CC-BY-4.0"], "2026-01-02"))


if __name__ == "__main__":
    unittest.main()
