#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

# Shows what a scanner wrote, in the workflow check.yml.
#
#   show.sh NAME FILE CODE FOLDER

set -euo pipefail

more=(--brief --problems "problems-$1-$4.json")
if [ "${IS_PULL_REQUEST:-}" = true ]; then more=(--changes changes); fi
exec python3 -I "$(dirname "$0")/scans.py" "$1" "$2" --code "$3" --root "$4" \
  --summary "$GITHUB_STEP_SUMMARY" "${more[@]}"
