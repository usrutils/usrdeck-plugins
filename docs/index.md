<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT
-->

# index.json

[index.json](../index.json) has the same content as the [catalogue](../PLUGINS.md), for programs. A maintainer writes both with a script at each merge, so nobody edits it by hand. This page is for people who want to read it, or who want to run a source of their own.

## A source of your own

A source is one `index.json` and the files that it names, on a web server with `https`. You can copy this repository and change `REPOSITORY` in `tools/common.py`, or write the file in any other way.

The part of usrdeck that reads such a file is being built and is not in a release yet. It will be off at first. Another source than this one can then only be set with `usrdeckctl` and not in the window, because whoever runs a source decides which programs people get from it.

## The file

| Key | |
|---|---|
| `format` | `1`. It goes up when an old reader would get something wrong. Refuse a higher number than you know |
| `name`, `homepage` | Of the source |
| `commit` | The commit that has the files, with 40 or 64 characters. It is not the commit of the index itself, which always comes later |
| `date` | The time of this commit in UTC, such as `2026-12-28T20:15:00Z` |
| `files` | The address in front of every path. It uses `https` on the server of the index, has `commit` in it and ends with `/`, so the files behind it never change |
| `categories` | A list of `id` and `name`, in the order of the catalogue |
| `plugins` | [The entries](#an-entry) |
| `removed` | [What was taken out](#removed) |

New keys can come without a new `format`, so ignore the ones that you do not know.

## An entry

These are the same as in [entry.toml](entry.md): `id`, `name`, `kind`, `author`, `version`, `description`, `category`, `usrdeck`, `license`, `homepage`, `source`, `account`, `tags`, `platforms`, `tested`, `needs`, `permissions`, `hosts`, `parts` and `linked`. All of them are always there. What an entry does not say is `null`, or an empty list. The rest is:

| Key | |
|---|---|
| `artwork` | As in `entry.toml`, and with `noncommercial`, `no_changes` and `share_alike`, which are `true` when the license says so |
| `page` | Where people can look at it |
| `reviewed` | `version` and `date` if a person has read exactly these files, or `null` |
| `approved` | `version`, `date` and `tested`, a list of systems, if the owner of the source has approved exactly these files and they were tried there, or `null`. It does not say that somebody has read them, so warn as you do without `reviewed` |
| `problem` | `since` and `text` if something was found in exactly these files, or `null`. Warn people and do not install it |
| `preview` | A [file](#files) |
| `folder` | The folder that gets installed, such as `moon.usrdeckweb`, or `null` if there is only a link |
| `base` | The path of this folder, such as `plugins/moon/moon.usrdeckweb/`, or `null` |
| `files` | All [files](#files) in the folder |

With the kinds `compiled` and `other-app` there is only the link: `files` is empty, and `linked` has `source`, `commit`, `file` and `sha256`. The file in the link comes from its author and not from this source.

The kind `included` is a plugin that is built into usrdeck. Show it as included. usrdeck already has it, so there is nothing to download. Whoever removed it can add it again from there. What the installed usrdeck says about its name and version counts more than the entry. `folder`, `base` and `linked` are `null`, and `files` is empty. `homepage` is its page in the guide, and `id` is the name of the plugin in usrdeck. In `hosts`, the name can be `*`, which means any server.

New kinds can come without a new `format`. Show an entry with a kind that you do not know, or leave it out, but do not install it, and go on with the others.

Entries that are hidden while somebody looks at them are left out.

## Files

```json
{ "path": "plugins/moon/moon.usrdeckweb/main.js", "size": 1707, "sha256": "…" }
```

The address is `files` of the source and then `path`, where special characters such as spaces are written like `%20`. A program that is started directly also has `"executable": true`. The path in the installed folder is what comes after `base`.

Compare the size and the checksum of every file before you use it. Check the paths too, also if you trust the source: they never start with `/` and never have `..` in them.

The checksum shows that a file is the one that the index names. It does not show that the file is harmless.

## Removed

| Key | |
|---|---|
| `id`, `name`, `versions`, `date` | What was taken out, and when |
| `why` | `harmful`, `rights`, `broken` or `author` |
| `what` | What was wrong with it. Can be empty |
| `todo` | What people should do who have it |

Tell people if they have something with this `id` installed that came from this source.

## Limits

usrdeck reads an index up to 8 MiB with up to 5000 entries, and files up to the [limits of an entry](entry.md#limits).
