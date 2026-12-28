#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 usrutils
# SPDX-License-Identifier: MIT

"""The rule for licenses, and the list behind it.

python3 tools/licenses.py            compares tools/licenses.json with the current list of SPDX
python3 tools/licenses.py --update   writes the current list into it
"""

import datetime
import json
import re
import sys
import urllib.request
from pathlib import Path

FILE = Path(__file__).resolve().parent / "licenses.json"
SOURCE = "https://raw.githubusercontent.com/spdx/license-list-data/main/json/licenses.json"

# THE RULE. Code needs a license that the OSI has approved. Artwork (pictures, sounds and icon
# packs) can also have one of these. To change what artwork may use, change only this line.
ARTWORK = re.compile(r"CC0-1\.0|CC-BY(-NC)?(-SA|-ND)?-\d.*")

LIST = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
OSI = frozenset(LIST.get("osi", ()))
CC = frozenset(LIST.get("creative_commons", ()))


class LicenseError(ValueError):
    """Says what is wrong and what to do, for the author of a plugin."""


def split(expression):
    """`MIT OR (ISC AND Zlib)` as nested lists: ["OR", "MIT", ["AND", "ISC", "Zlib"]]."""
    if not isinstance(expression, str) or len(expression) > 200:
        raise LicenseError("the license has to be a short text, such as \"MIT\"")
    words = re.findall(r"[()]|[^\s()]+", expression)
    place = 0

    def one():
        nonlocal place
        word = words[place] if place < len(words) else ""
        place += 1
        if word == "(":
            inner = some("OR")
            if place >= len(words) or words[place] != ")":
                raise LicenseError(f"a bracket is not closed in {expression!r}")
            place += 1
            return inner
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+-]*", word) or word in ("AND", "OR", "WITH"):
            raise LicenseError(f"{expression!r} is not an SPDX expression. Write an id such as "
                               '"MIT", or ids with AND, OR and brackets')
        return word

    def some(kind):
        nonlocal place
        below = (lambda: some("AND")) if kind == "OR" else one
        parts = [below()]
        while place < len(words) and words[place] == kind:
            place += 1
            parts.append(below())
        return parts[0] if len(parts) == 1 else [kind, *parts]

    tree = some("OR")
    if place != len(words):
        raise LicenseError(f"{expression!r} is not an SPDX expression that this check knows. "
                           "Use ids with AND, OR and brackets")
    return tree


def ids(tree):
    return [tree] if isinstance(tree, str) else [i for part in tree[1:] for i in ids(part)]


def fits(tree, is_good):
    """With OR one good license is enough, with AND all have to be good."""
    if isinstance(tree, str):
        return is_good(tree)
    return (any if tree[0] == "OR" else all)(fits(part, is_good) for part in tree[1:])


def is_artwork_license(name):
    return name in CC and ARTWORK.fullmatch(name) is not None


def _hint(name):
    if name in CC:
        return (f"{name} is a license for artwork, not for code. Choose one for the code that the "
                "OSI has approved, such as MIT, and name the artwork in [[artwork]]")
    if f"{name}-only" in OSI:
        return f"write {name}-only or {name}-or-later instead of {name}"
    if name.endswith("+"):
        return f"write {name[:-1]}-or-later, or the id without the plus"
    return (f"{name} is not in the list of licenses that the OSI has approved. Look at "
            "https://opensource.org/licenses and use the SPDX id from there")


def check_code(expression):
    """Fails unless code may be under it. Gives the ids in it."""
    tree = split(expression)
    if not fits(tree, OSI.__contains__):
        raise LicenseError(_hint(next(i for i in ids(tree) if i not in OSI)))
    return ids(tree)


def check_artwork(expression):
    """The same for pictures, sounds and icons."""
    tree = split(expression)
    if not fits(tree, lambda name: name in OSI or is_artwork_license(name)):
        name = next(i for i in ids(tree) if i not in OSI and not is_artwork_license(i))
        raise LicenseError(f"{name} does not work for artwork here. Use a Creative Commons license "
                           "such as CC-BY-4.0, CC0-1.0, or one that the OSI has approved")
    return ids(tree)


def needs_credit(expression):
    return any(name.startswith("CC-BY") for name in ids(split(expression)))


def _has(expression, part):
    return any(name in CC and part in name.split("-") for name in ids(split(expression)))


def is_noncommercial(expression):
    return _has(expression, "NC")


def forbids_changes(expression):
    return _has(expression, "ND")


def is_share_alike(expression):
    return _has(expression, "SA")


def address_of(name):
    """What the address of a Creative Commons license starts with."""
    match = re.fullmatch(r"CC-(BY(?:-[A-Z]{2})*?)-(\d\.\d)(?:-([A-Z]+))?", name)
    if not match:
        return "https://creativecommons.org/publicdomain/zero/1.0/"
    kind, version, country = match.groups()
    place = f"{country.lower()}/" if country else ""
    return f"https://creativecommons.org/licenses/{kind.lower()}/{version}/{place}"


# A few words of each text that no other license has. Compared without case and line breaks.
_BSD = "redistribution and use in source and binary forms"
_MIT = "permission is hereby granted, free of charge, to any person obtaining a copy"
_GPL = "gnu general public license"
PHRASES = {
    "MIT": [_MIT, "the above copyright notice and this permission notice"],
    "MIT-0": [_MIT, "!the above copyright notice and this permission notice"],
    "ISC": ["permission to use, copy, modify, and/or distribute this software for any purpose",
            "provided that the above copyright notice"],
    "0BSD": ["permission to use, copy, modify, and/or distribute this software for any purpose",
             "!provided that the above copyright notice"],
    "BSD-2-Clause": [_BSD, "!neither the name"],
    "BSD-3-Clause": [_BSD, "neither the name"],
    "Apache-2.0": ["apache license", "version 2.0, january 2004"],
    "GPL-2.0-only": [_GPL, "version 2, june 1991"],
    "GPL-3.0-only": [_GPL, "version 3, 29 june 2007", "!gnu lesser general public license version 3"],
    "LGPL-2.1-only": ["gnu lesser general public license", "version 2.1, february 1999"],
    "LGPL-3.0-only": ["gnu lesser general public license", "version 3, 29 june 2007",
                      "additional permissions listed below"],
    "AGPL-3.0-only": ["gnu affero general public license", "version 3, 19 november 2007"],
    "MPL-2.0": ["mozilla public license version 2.0"],
    "EPL-2.0": ["eclipse public license - v 2.0"],
    "EUPL-1.2": ["european union public licence", "1.2"],
    "BSL-1.0": ["boost software license - version 1.0"],
    "Unlicense": ["this is free and unencumbered software released into the public domain"],
    "Zlib": ["this software is provided 'as-is'", "altered source versions must be plainly marked"],
    "OFL-1.1": ["sil open font license", "version 1.1"],
    "Artistic-2.0": ["the artistic license 2.0"],
}
# Texts that take something away again. Nothing with one of these is open source.
LIMITS = ["commons clause", "business source license", "elastic license", "server side public license",
          "polyform", "functional source license", "non-commercial", "noncommercial",
          "source-available", "source available license", "sustainable use license"]


def _plain(text):
    return " ".join(re.sub(r"[“”]", '"', text.replace("’", "'")).lower().split())


def _known(name):
    return name.replace("-or-later", "-only")


def _is_in(name, plain):
    return all((p[1:] not in plain) if p[0] == "!" else (p in plain) for p in PHRASES[name])


def compare_text(expression, texts):
    """Does the text of the license files fit? Gives a list of ("error" or "look", message)."""
    tree = split(expression)
    plains = [plain for plain in map(_plain, texts) if "creative commons" not in plain]
    found = {name for name in PHRASES if any(_is_in(name, plain) for plain in plains)}
    problems = []
    for limit in LIMITS:
        # The GPL itself has the word "noncommercial", about how to pass on the source.
        some = [p for p in plains if "commercial" not in limit or _GPL not in p]
        if any(limit in plain for plain in some):
            problems.append(("error", f"a license file has the words \"{limit}\". Open source "
                                      "licenses do not have such limits"))
    unknown = sorted({name for name in ids(tree) if _known(name) not in PHRASES})
    if not fits(tree, lambda name: _known(name) in found or name in unknown):
        others = f", but the text looks like {', '.join(sorted(found))}" if found else ""
        problems.append(("error", f"no license file has the full text of {expression}{others}"))
    elif unknown:
        problems.append(("look", f"this check does not know the text of {', '.join(unknown)}. "
                                 "Compare it with https://spdx.org/licenses/"))
    return problems


def fetch():
    request = urllib.request.Request(SOURCE, headers={"User-Agent": "usrdeck-plugins"})
    with urllib.request.urlopen(request, timeout=30) as answer:
        return read_spdx(json.loads(answer.read(20_000_000)))


def read_spdx(data):
    now = [i for i in data["licenses"] if not i["isDeprecatedLicenseId"]]
    names = [i["licenseId"] for i in now]
    return {
        "source": SOURCE,
        "note": "Ids that SPDX marks with isOsiApproved, and the ids of Creative Commons. "
                "Written by tools/licenses.py --update",
        "version": data["licenseListVersion"],
        "date": data["releaseDate"][:10],
        "read_on": datetime.date.today().isoformat(),
        "osi": sorted(i["licenseId"] for i in now if i["isOsiApproved"]),
        "creative_commons": sorted(name for name in names if name.startswith(("CC-BY-", "CC0-"))),
    }


def main():
    new = fetch()
    is_same = True
    for key in ("osi", "creative_commons"):
        old_ids, new_ids = set(LIST.get(key, ())), set(new[key])
        for sign, some in (("+", new_ids - old_ids), ("-", old_ids - new_ids)):
            for name in sorted(some):
                is_same = False
                print(f"{sign} {name} ({key})")
    if "--update" in sys.argv[1:]:
        FILE.write_text(json.dumps(new, indent=1) + "\n", encoding="utf-8")
        print(f"Wrote {FILE.name} from the list of {new['date']}")
        return 0
    print("The list is up to date" if is_same else "Look at the changes, then run it with --update")
    return 0 if is_same else 1


if __name__ == "__main__":
    sys.exit(main())
