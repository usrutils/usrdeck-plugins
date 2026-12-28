#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

# Gets the scanners on a runner of GitHub, into the folder "scanners". Every download is compared
# with a checksum, and ClamAV comes from Ubuntu, which signs it.
#
#   scanners.sh clamav gitleaks osv bandit

set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
mkdir -p scanners

get() { # address, checksum, file
  curl --fail --silent --show-error --location --proto '=https' --max-time 120 --retry 3 --output "$3" "$1"
  echo "$2  $3" | sha256sum --check --quiet
}

for scanner in "$@"; do
  case $scanner in
    clamav)
      sudo apt-get update -qq
      sudo DEBIAN_FRONTEND=noninteractive apt-get install -qq --no-install-recommends clamav clamav-freshclam > /dev/null
      # The service has the lock while it runs.
      sudo systemctl stop clamav-freshclam || true
      sudo freshclam --quiet || { sleep 30; sudo freshclam --quiet; }
      clamscan --version
      ;;
    gitleaks) # 8.30.1
      get https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz \
        551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb scanners/gitleaks.tar.gz
      tar -xzf scanners/gitleaks.tar.gz -C scanners gitleaks
      scanners/gitleaks version
      ;;
    osv) # 2.8.1
      get https://github.com/google/osv-scanner/releases/download/v2.8.1/osv-scanner_linux_amd64 \
        57f5f728d1d2e5fe74c38e9e900d3ce707316b206360cfc3a798eb997d183b1f scanners/osv-scanner
      chmod +x scanners/osv-scanner
      scanners/osv-scanner --version
      ;;
    bandit)
      python3 -m venv scanners/python
      scanners/python/bin/pip install --quiet --disable-pip-version-check --no-deps --only-binary :all: \
        --require-hashes --requirement "$here/scan-requirements.txt"
      scanners/python/bin/bandit --version | head -1
      ;;
    *)
      echo "There is no scanner $scanner" >&2
      exit 2
      ;;
  esac
done
