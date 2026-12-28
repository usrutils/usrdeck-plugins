#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""Downloads the release files that entries link to, only as data, and compares their checksums.

The files get names of our own and are never unpacked, changed to a program or started. The
license in the linked source is compared too.
"""

import argparse
import hashlib
import ipaddress
import socket
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check  # noqa: E402
import common  # noqa: E402
import licenses  # noqa: E402
import pull_request  # noqa: E402
import results  # noqa: E402
from common import Finding  # noqa: E402

MAX_FILE = 200 * common.MIB
MAX_LICENSE = 256 * 1024
# Where files of a release really are. A redirect to anywhere else is refused.
HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com",
         "raw.githubusercontent.com", "gitlab.com", "codeberg.org"}
RAW = {"github.com": "https://raw.githubusercontent.com/{name}/{commit}/{file}",
       "gitlab.com": "https://gitlab.com/{name}/-/raw/{commit}/{file}",
       "codeberg.org": "https://codeberg.org/{name}/raw/commit/{commit}/{file}"}
LICENSE_FILES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "COPYING", "LICENSE-MIT", "LICENSE-APACHE")


class Refused(Exception):
    pass


class Gone(Exception):
    pass


def check_address(address, look_up=socket.getaddrinfo):
    parts = urlsplit(address)
    if parts.scheme != "https" or parts.hostname not in HOSTS or parts.port not in (None, 443) or parts.username:
        raise Refused("leads to a server that is not allowed")
    for *_, where in look_up(parts.hostname, 443, proto=socket.IPPROTO_TCP):
        if not ipaddress.ip_address(where[0]).is_global:
            raise Refused("leads to a private address")


class Redirects(urllib.request.HTTPRedirectHandler):
    max_redirections = 4

    def redirect_request(self, request, file, code, message, headers, address):
        check_address(address)
        return super().redirect_request(request, file, code, message, headers, address)


def fetch(address, most, write):
    check_address(address)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), Redirects)
    request = urllib.request.Request(address, headers={"User-Agent": "usrdeck-plugins"})
    size = 0
    try:
        with opener.open(request, timeout=30) as answer:
            while block := answer.read(1 << 20):
                size += len(block)
                if size > most:
                    raise Refused(f"is larger than {most // 1024} KiB")
                write(block)
    except urllib.error.HTTPError as error:
        if error.code in (404, 410):
            raise Gone from None
        raise


def look_at(name, entry, folder):
    """Findings for one entry. The file is in `folder` afterwards, for the virus scan."""
    link, path = entry.get("linked"), f"plugins/{name}/entry.toml"

    def finding(level, rule, message):
        return Finding(level, rule, path, 0, message)

    if not isinstance(link, dict) or not check.is_source(str(link.get("source"))) or \
            not check.is_release(str(link.get("file")), link["source"]):
        return []  # check.py has said it already
    found, file = [], folder / f"{name}.data"
    checksum = hashlib.sha256()
    try:
        with open(file, "wb") as out:
            fetch(link["file"], MAX_FILE, lambda block: (out.write(block), checksum.update(block)))
        if checksum.hexdigest() != link.get("sha256"):
            found.append(finding("error", "link", "the linked file is not the one that the entry describes. Its "
                                                  "checksum is different"))
    except Gone:
        found.append(finding("error", "link", "the linked file is not there any more"))
    except Refused as error:
        found.append(finding("error", "link", f"the linked file {error}"))
    except OSError:
        found.append(finding("error", "unreachable", "the linked file could not be downloaded. Run the check again"))
    return found + compare_license(link, entry, finding)


def compare_license(link, entry, finding):
    parts = urlsplit(link["source"])
    texts = []
    for name in LICENSE_FILES:
        data = bytearray()
        try:
            fetch(RAW[parts.hostname].format(name=parts.path.strip("/"), commit=link.get("commit"), file=name),
                  MAX_LICENSE, data.extend)
            texts.append(data.decode("utf-8", "replace"))
        except Gone:
            continue
        except Refused as error:
            return [finding("error", "license", f"the license file of the source {error}")]
        except OSError:
            return [finding("error", "unreachable", "the linked source could not be read. Run the check again")]
    if not texts:
        return [finding("error", "license", "there is no LICENSE file in the source at this commit, or the commit "
                                            "does not exist")]
    try:
        return [finding(level, "license", f"in the linked source, {message}")
                for level, message in licenses.compare_text(str(entry.get("license")), texts)]
    except licenses.LicenseError:
        return []


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=common.HERE)
    parser.add_argument("--changes", type=Path, help="only the plugins in this list of a pull request")
    parser.add_argument("--folder", type=Path, required=True, help="where the files go")
    results.add_options(parser)
    options = parser.parse_args()
    options.folder.mkdir(parents=True, exist_ok=True)
    entries = common.load_all(options.root)
    if options.changes:
        changes = pull_request.read_changes(options.changes.read_bytes())
        changed, _ = pull_request.sort_paths(path for _, path in changes)
        entries = {name: entry for name, entry in entries.items() if name in changed}
    entries = {name: entry for name, entry in entries.items()
               if entry.get("kind") in common.LINKED and common.ID.fullmatch(name)}
    findings = [f for name, entry in entries.items() for f in look_at(name, entry, options.folder)]
    return results.report("Linked files", findings, options, f"{len(entries)} links")


if __name__ == "__main__":
    sys.exit(main())
