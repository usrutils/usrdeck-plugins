#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Writes the catalogue and hands it to the job that saves it. For the workflow after a merge."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402
import github  # noqa: E402

if __name__ == "__main__":
    subprocess.run([sys.executable, "-I", str(common.HERE / "tools/catalogue.py")], check=True)
    github.hand_over(["PLUGINS.md", "REMOVED.md", "index.json"])
