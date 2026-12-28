#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

# Runs one scanner over a folder and shows what it found. For check.yml, after scanners.sh.
#
#   scan.sh clamav|gitleaks|osv|bandit|codeql ROOT [FOLDER]
#
# ROOT is taken off the paths in the result. The scanners get their settings from here, because a
# plugin could bring settings that hide something. They only read the files.

set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
settings=$here/scan-settings
scanner=$1
root=$2
folder=${3:-$root/plugins}
report=$scanner-$(basename "$root").report
code=0

case $scanner in
  clamav)
    clamscan --recursive --infected --no-summary --follow-dir-symlinks=0 --follow-file-symlinks=0 \
      --alert-exceeds-max=yes --max-filesize=200M --max-scansize=800M "$folder" > "$report" || code=$?
    ;;
  gitleaks)
    scanners/gitleaks dir "$folder" --config "$settings/gitleaks.toml" --gitleaks-ignore-path "$settings" \
      --ignore-gitleaks-allow --redact --no-banner --log-level error --exit-code 0 \
      --report-format json --report-path "$report" || code=$?
    ;;
  osv)
    scanners/osv-scanner scan source --recursive --no-ignore --config "$settings/osv.toml" \
      --format json --output-file "$report" "$folder" 2> osv.log || code=$?
    ;;
  bandit)
    scanners/python/bin/bandit --recursive "$folder" --ini "$settings/bandit.ini" --ignore-nosec --exit-zero \
      --quiet --format json --output "$report" || code=$?
    ;;
  codeql) # The action has written it already
    report=codeql/javascript.sarif
    ;;
  *)
    echo "There is no scanner $scanner" >&2
    exit 2
    ;;
esac

more=(--brief --problems "problems-$scanner-$(basename "$root").json")
if [ "${IS_PULL_REQUEST:-}" = true ]; then more=(--changes changes); fi
exec python3 -I "$here/scans.py" "$scanner" "$report" --code "$code" --root "$root" \
  --summary "${GITHUB_STEP_SUMMARY:-/dev/null}" "${more[@]}"
