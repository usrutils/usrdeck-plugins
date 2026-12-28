# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

import re
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "tools")]

import common  # noqa: E402
import labels  # noqa: E402
import pull_request  # noqa: E402


class Labels(unittest.TestCase):
    def test_the_file(self):
        some = labels.wanted()
        names = [one["name"].lower() for one in some]
        self.assertEqual(len(names), len(set(names)))
        for one in some:
            self.assertRegex(one["color"], r"^[0-9a-f]{6}$")
            self.assertLessEqual(len(one["description"]), 100)
            self.assertLessEqual(len(one["name"]), 50)

    def test_everything_in_an_entry_has_a_label(self):
        names = {one["name"] for one in labels.wanted()}
        for family, keys in (("kind", common.KINDS), ("category", common.CATEGORIES), ("platform", common.PLATFORMS)):
            self.assertEqual({f"{family}: {key}" for key in keys} - names, set())

    def test_the_plan(self):
        new = [{"name": "type: problem", "color": "ff0000", "description": "a", "was": "bug"},
               {"name": "type: new", "color": "ff0000", "description": "b", "was": None}]
        now = [{"name": "bug", "color": "000000", "description": None},
               {"name": "mine", "color": "000000", "description": None}]
        steps, others = labels.plan(new, now)
        self.assertEqual([(what, old) for what, old, _ in steps], [("rename", "bug"), ("create", None)])
        self.assertEqual(others, ["mine"])
        done = [{k: v for k, v in one.items() if k != "was"} for one in new]
        self.assertEqual(labels.plan(new, done), ([], []))


class Forms(unittest.TestCase):
    def test_forms_only_use_labels_that_exist(self):
        names = {one["name"] for one in labels.wanted()}
        for form in (common.HERE / ".github/ISSUE_TEMPLATE").glob("*.yml"):
            line = re.search(r"^labels: \[(.*)\]$", form.read_text(encoding="utf-8"), re.M)
            for name in re.findall(r'"([^"]+)"', line[1]) if line else []:
                self.assertIn(name, names, form.name)

    def test_the_form_asks_for_the_same_as_a_pull_request(self):
        template = (common.HERE / pull_request.TEMPLATE).read_text(encoding="utf-8")
        form = (common.HERE / ".github/ISSUE_TEMPLATE/submit.yml").read_text(encoding="utf-8")
        for _, _, key in pull_request.BOX.findall(template):
            self.assertIn(f"**{key}:**", form)


if __name__ == "__main__":
    unittest.main()
