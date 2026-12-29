<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT
-->

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo/usrdeck-lockup-on-dark.svg">
    <img alt="usrdeck" src="assets/logo/usrdeck-lockup-on-light.svg" width="370">
  </picture>
</p>

<p align="center">Plugins, widgets and icon packs for usrdeck, made by the people who use it.</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/keys-on-dark.svg">
    <img alt="" src="assets/keys-on-light.svg" width="630">
  </picture>
</p>

<p align="center">
  <a href="PLUGINS.md"><b>All plugins</b></a> ·
  <a href="https://github.com/usrutils/usrdeck">usrdeck</a> ·
  <a href="https://deck.usrutils.org/customize/plugins/">Write a plugin</a> ·
  <a href="https://deck.usrutils.org/customize/html-widgets/">Write a widget</a>
</p>

[usrdeck](https://github.com/usrutils/usrdeck) is an editor and daemon for stream controllers on Linux and Windows. Here, people share what they made for it.

> [!TIP]
> **Submissions are open.** [Share a plugin](CONTRIBUTING.md) with a pull request, or with [the form](https://github.com/usrutils/usrdeck-plugins/issues/new?template=submit.yml) if you do not use git.

## What belongs here

- **Native plugins:** programs in any language, in a folder `NAME.usrdeck`
- **HTML widgets:** pages for a key or the touch strip, in a folder `NAME.usrdeckweb`
- **Code for the widget Custom:** HTML, CSS and JavaScript to paste into the editor
- **Icon packs:** folders with SVG or PNG files

**The code of everything in here is free and open source**, under a license that the [Open Source Initiative](https://opensource.org/licenses) has approved. Pictures, sounds and icons can also be under a Creative Commons license. Those can have terms of their own, such as "not for commercial use", and are then not open source. The catalogue says so at each entry.

## Install one

[PLUGINS.md](PLUGINS.md) lists everything. usrdeck cannot install from this collection by itself yet, so you copy a folder:

1. Press **Code > Download ZIP** at the top of this page, and unpack the file. Or use `git clone https://github.com/usrutils/usrdeck-plugins`.
2. Copy the folder inside of `plugins/NAME/` that ends in `.usrdeck` or `.usrdeckweb` into the [plugin folder](https://deck.usrutils.org/reference/settings/#folders) of usrdeck. In the editor, **Settings > Plugins > Open folder** opens it.
3. Press **Reload** there. If the plugin asks for permissions, usrdeck shows them first.

On Linux it can look like this:

```sh
cp -r plugins/moon/moon.usrdeckweb ~/.local/share/usrutils/usrdeck/plugins/
usrdeckctl plugin reload
```

On Windows, in PowerShell:

```powershell
Copy-Item -Recurse plugins\moon\moon.usrdeckweb $env:LOCALAPPDATA\usrutils\usrdeck\data\plugins\
usrdeckctl plugin reload
```

For an update, delete the old folder first. Your keys keep their settings. For an **icon pack**, open the icon search in usrdeck and choose **Add icon pack…**. **Code for Custom** goes into the widget Custom, which you add from the action list.

## What the marks mean

| | |
|---|---|
| <img src="assets/marks/listed.svg" alt="" width="16" height="16"> Listed | The entry is complete, and the automatic checks found nothing that stops it. Nobody promises to have read all of the code |
| <img src="assets/marks/reviewed.svg" alt="" width="16" height="16"> Reviewed at this version | A person has also read the files of exactly this version. People miss things, so this is no guarantee either |
| <img src="assets/marks/approved.svg" alt="" width="16" height="16"> Approved by usrutils | The owner of usrutils approved exactly this version, and it was tried on the systems that stand there. This does not say that a person has read all files, and it is no guarantee |
| <img src="assets/marks/compiled.svg" alt="" width="16" height="16"> Compiled, not built by us | You download a finished program from its author. We link to the source, but cannot tell whether the program was made from it |
| <img src="assets/marks/included.svg" alt="" width="16" height="16"> Comes with usrdeck | It is a part of usrdeck itself. There is nothing to install |
| <img src="assets/marks/problem.svg" alt="" width="16" height="16"> Problem found | Something is wrong with it. Do not install it for now |

## Share yours

1. Make a folder `plugins/ID/` with your plugin, a preview picture and an [entry.toml](docs/entry.md).
2. Run `python3 tools/check.py ID` and fix what it finds.
3. Open a pull request and tick the boxes in its text.

[CONTRIBUTING.md](CONTRIBUTING.md) explains it step by step, and says what is allowed and what happens after that. You agree to the [terms](TERMS.md), which are one page.

## What the checks do

Every pull request goes through [our own rules](tools/check.py) and through ClamAV, Gitleaks, OSV-Scanner, Bandit and CodeQL. The whole collection goes through them again once a week. They look for programs and archives, hidden characters, obfuscated code, passwords, code that is loaded from elsewhere, and permissions or servers that an entry does not name. Nothing that people send is started for that. Then a person decides.

**This finds known signs. It cannot prove that a plugin is harmless.** Some code will get past all of it.

- A **native plugin** is a program. It can do everything that you can do, and usrdeck cannot stop it.
- An **HTML widget** can only do what you allow it when usrdeck asks. Read that question.

If something looks harmful, please [tell us privately](SECURITY.md). [REMOVED.md](REMOVED.md) lists what was taken out, and why.

## At your own risk

Apart from what comes with usrdeck, the plugins come from their authors, who are responsible for them. usrutils does not make or support those plugins and does not guarantee that they work or do no damage. Whether you install one is your decision. Keep a copy of files that matter to you.

usrdeck and this collection are independent projects. They are not made, approved or supported by Elgato, Corsair or the makers of other devices, apps and services. Names of others are only used to say what something works with.

If something in here belongs to you and is used without permission, [this is how you reach us](CONTRIBUTING.md#if-you-own-something-in-here).

## License

| | License |
|---|---|
| Scripts, workflows, texts and graphics of this repository | [MIT](LICENSE) |
| The listings: `entry.toml`, and `PLUGINS.md` and [index.json](docs/index.md), which are made from them | MIT, as their authors agreed in the [terms](TERMS.md) |
| Everything else in `plugins/ID/` | The license of its author, named in `entry.toml` |
| The name usrdeck and the logo | [All rights reserved](assets/logo/LICENSE.txt) |

usrdeck is part of [usrutils](https://github.com/usrutils).
