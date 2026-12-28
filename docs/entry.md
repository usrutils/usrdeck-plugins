<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT
-->

# entry.toml

Every plugin has a folder `plugins/ID/` with a file `entry.toml`. It says what stands in the [catalogue](../PLUGINS.md).

```
plugins/moon/
  entry.toml
  preview.png
  moon.usrdeckweb/      the folder that people copy
    widget.toml
    index.html
    LICENSE
```

```toml title="plugins/moon/entry.toml"
id = "moon"
name = "Moon"
kind = "html"
author = "your-name-on-github"
version = "1.0"
description = "The moon as it looks tonight, with the name of its phase."
license = "MIT"
category = "time"
tags = ["moon", "sky", "night"]
platforms = ["linux", "windows"]
tested = ["linux"]
usrdeck = "1-rw"
preview = "preview.png"

listing = "MIT"
terms = "2026-12-28"
```

## Keys

| Key | |
|---|---|
| `id` | The name of the folder: small letters, digits and `-`. It stays the same forever |
| `name`, `version` | The same as in `plugin.toml` or `widget.toml`. The name can say what it works with, such as "Controls for Spotify", but cannot be only the name of another product |
| `kind` | See [below](#kinds) |
| `author` | Your name on GitHub. Nothing else about you is needed, so please leave out mail addresses |
| `description` | One sentence, 160 characters at most |
| `license` | Of the code, as an [SPDX id](https://spdx.org/licenses/). See [licenses](#licenses) |
| `category` | `time`, `music`, `system`, `home`, `chat`, `streaming`, `games`, `work`, `icons`, `fun` or `other` |
| `tags` | Up to 8 words. Optional |
| `platforms` | Where it should work: `linux`, `windows` |
| `tested` | Where you have really tried it. Optional |
| `usrdeck` | The oldest [version](https://deck.usrutils.org/versions/) of usrdeck that it works with |
| `needs` | Programs that people must have, such as `["python3"]`. Optional |
| `account` | One sentence, if it needs an account or a paid service of somebody else. Optional |
| `homepage`, `source` | Addresses with `https://`. Optional |
| `preview` | A picture of it on the deck: `preview.png`, `.jpg`, `.webp` or `.svg`, 512 KiB at most |
| `listing` | Always `"MIT"`. It is about the text in this file and not about your plugin. See the [terms](../TERMS.md) |
| `terms` | The version of the [terms](../TERMS.md) that you agree to |

## Kinds

| Kind | What it is | Folder |
|---|---|---|
| `native` | A [native plugin](https://deck.usrutils.org/customize/plugins/), as source | `ID.usrdeck/` |
| `html` | An [HTML widget](https://deck.usrutils.org/customize/html-widgets/#a-widget-in-a-folder) | `ID.usrdeckweb/` |
| `custom` | Code for the widget [Custom](https://deck.usrutils.org/customize/html-widgets/#custom): `index.html`, `style.css`, `main.js` | `ID.custom/` |
| `icons` | An [icon pack](https://deck.usrutils.org/customize/icon-packs/) with a `pack.toml` | `ID/` |
| `compiled` | A native plugin that has to be built. [Only a link](#links) | None |
| `other-app` | A plugin in the format of the Stream Deck app. [Only a link](#links) | None |
| `included` | A plugin that is [a part of usrdeck](#part-of-usrdeck). Only for maintainers | None |

## Permissions

If your plugin has something in `wants`, say for each why:

```toml
[[permissions]]
name = "network:api.example.org"
why = "Gets the times of the next trains"
```

The names have to be the same as in `plugin.toml` or `widget.toml`. For `custom` they are what people allow in the editor.

A native plugin can talk to servers without asking. Name them too:

```toml
[[hosts]]
name = "api.example.org"
why = "Gets the times of the next trains"
```

## Licenses

**Code** needs a license that the [OSI](https://opensource.org/licenses) has approved, such as `MIT`, `Apache-2.0`, `GPL-3.0-or-later` or `EUPL-1.2`. You can combine them: with `MIT OR Apache-2.0` one of them has to be approved, with `MIT AND Apache-2.0` both. Put the full text as `LICENSE` into the folder that people copy.

**Artwork** means pictures, sounds and icons. It can also be under a [Creative Commons](https://creativecommons.org/share-your-work/cclicenses/) license, but then it has to be named. All of these except `CC0-1.0` need the credit:

```toml
[[artwork]]
license = "CC-BY-4.0"
files = ["moon.usrdeckweb/*.svg"]
author = "Mia"
source = "https://example.org/moons"
license_url = "https://creativecommons.org/licenses/by/4.0/"
changed = true
changes = "other colors"
```

`files` are patterns, and the paths start in `plugins/ID/`. `changes` is optional. With an ND license, changed work of somebody else cannot be shared. If it is your own, write `own_work = true`.

Fonts count as code here, because they need an approved license such as `OFL-1.1`. An SVG file with a script in it is code as well.

**Code of others** in your folder is named like this, and needs an approved license too:

```toml
[[parts]]
license = "MIT"
files = ["moon.usrdeckweb/chart.js"]
author = "Eve"
source = "https://example.org/chart"
```

## Links

Finished programs do not belong into this repository. The entry has a link instead, and people see that it was not built by us:

```toml
[linked]
source = "https://github.com/you/project"
commit = "the full commit, with 40 or 64 characters, that the file was built from"
file = "https://github.com/you/project/releases/download/v1.0/project-linux.zip"
sha256 = "the checksum of this file"
```

The source has to be public on GitHub, GitLab or Codeberg, with the same license as in the entry. If you replace the file later, the checksum does not fit any more and the entry gets a warning. So make a new release and a new version instead.

For `other-app`, the license has to allow people to use the plugin outside of the Stream Deck app. usrdeck does not run protected plugins, so those cannot be listed.

## Part of usrdeck

Some plugins are built into usrdeck, such as the weather. They are in the catalogue so that people find them, with nothing to install. Only maintainers of this repository send such an entry, and the check makes sure of it.

- `id` is the name of the plugin in usrdeck. Nobody else can use these ids.
- `source` is its folder in the repository of usrdeck, at a full commit that is public.
- `homepage` is its page in the guide on deck.usrutils.org.
- `version` and `usrdeck` are both the first version of usrdeck that this entry is right for.
- `[[hosts]]` names its servers. Here the name can be `"*"`, when another program names the address, such as a music player for its covers.
- There are no files beside `entry.toml` and the preview.

## Limits

| | |
|---|---|
| A file | 1 MiB |
| All files of a plugin | 300 files, 5 MiB |
| An icon pack | 5000 files, 20 MiB |
