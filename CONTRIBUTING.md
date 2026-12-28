<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT
-->

# Share a plugin

> [!NOTE]
> Submissions are not open yet, and the private way to report something is switched on together with them. Until then, some links on this page lead nowhere.

You can send native plugins, HTML widgets, code for Custom and icon packs. There are two ways:

- **A pull request**, if you know git. This is the faster way, because the checks run at once.
- **[The form](https://github.com/usrutils/usrdeck-plugins/issues/new?template=submit.yml)**, if you do not. Somebody of us then makes the pull request from it and links to your issue.

## Before you start

- **The code has to be free and open source**, under a license that the [OSI](https://opensource.org/licenses) has approved. Free means without a price and without parts that only work after a payment.
- **Pictures, sounds and icons** can also be under a Creative Commons license, if [the entry names it](docs/entry.md#licenses).
- If it needs an account or a paid service of somebody else, the entry says so.
- Read the [terms](TERMS.md). They are one page.

## With a pull request

1. Fork this repository, and make the folder `plugins/ID/` with your plugin, an `entry.toml` and a preview picture. [docs/entry.md](docs/entry.md) explains all of it, and [plugins/moon](plugins/moon) is an example.
2. Check it on your computer. This needs only Python 3.11 or newer:

   ```sh
   python3 tools/check.py ID
   ```

3. Commit with `git commit -s`, open the pull request, and tick the boxes in its text.

The `-s` adds a line `Signed-off-by`. With it you confirm the [Developer Certificate of Origin](https://developercertificate.org/), which says that you may share what you send. The line has a name and a mail address in it that everybody can read. The name can be your GitHub name, and the address can be the one that GitHub offers in its [mail settings](https://github.com/settings/emails) to hide your own.

Do not change `PLUGINS.md`. A script does that after the merge.

## What happens then

1. **Checks** run on your pull request. They read your files and never start them. If something has to be fixed, the comment under your pull request links to the list. Push again, and they run again.
2. **A person** looks at it: the owner of usrutils, or somebody the owner asked. [REVIEWING.md](REVIEWING.md) is what they go through, so you can look at it first.
3. After the merge it is **listed** in the [catalogue](PLUGINS.md). Nothing is merged automatically, whatever the checks say.
4. If somebody has also read all files, it is marked as **reviewed at this version**.

This is a free-time project, so there is no promise how long it takes. Harmful plugins come first, then security updates, broken plugins, updates, and new plugins. Small plugins with few permissions are quicker to read.

## Updates

Send a pull request with the new files and a higher `version`. It goes through the same checks. New permissions, servers, authors and licenses are pointed out to the reviewer, so say why they are needed. The mark "reviewed" is gone until somebody has read the new version.

Only the author can change a plugin. If you want to fix the plugin of somebody else, ask them first, or [report the problem](https://github.com/usrutils/usrdeck-plugins/issues/new?template=problem.yml).

## Take it back

Send a pull request that deletes your folder, or use [the form for removal](https://github.com/usrutils/usrdeck-plugins/issues/new?template=removal.yml). You do not have to give a reason. The files stay in the history of git, and people who have them can keep using them under your license.

## What is not allowed

- Anything harmful, hidden, or different from what the description says
- Watching or recording people who do not know about it, or harassing them
- Getting around copy protection, or cheating in online games
- Clearly breaking the rules of the service that it works with
- Sexual or illegal content
- Logos, covers, pictures, sounds or code of others without permission
- Names, icons or texts that look as if it came from another company or project. "For Spotify" is fine if it works with Spotify, "Spotify" as its name is not
- Programs, archives, minified or obfuscated code. Send the source as you wrote it
- Code that is loaded from the internet, or that installs something

## If you own something in here

If a plugin uses something of yours without permission, use [the form for removal and rights](https://github.com/usrutils/usrdeck-plugins/issues/new?template=removal.yml), or [write to us privately](https://github.com/usrutils/usrdeck-plugins/security/advisories/new) if it should not be public. Please say:

- which entry and which file it is about
- what it is that belongs to you, and where people can see that
- what you want: removal, or for example a credit

If it sounds plausible, we hide the entry while we look at it. The author can answer in the issue. After that the entry comes back, is changed, or is removed. [REMOVED.md](REMOVED.md) then says which plugin it was and why, without names of people.

Something harmful goes to us privately, see [SECURITY.md](SECURITY.md).

## Change the repository itself

Fixes of the texts, checks and forms are welcome in a pull request of their own. Delete the boxes from its text, because they are only for plugins. Run the tests first:

```sh
python3 -m unittest discover -s tests
```
