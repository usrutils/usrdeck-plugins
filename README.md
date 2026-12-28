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

[usrdeck](https://github.com/usrutils/usrdeck) is an editor and daemon for stream controllers on Linux and Windows. This repository is going to be the place where people share what they made for it.

> [!NOTE]
> **Submissions are not open yet.** The rules, the checks and the forms are being built right now. Please wait with pull requests until this note is gone.

## What belongs here

- **Native plugins:** programs in any language, in a folder `NAME.usrdeck`
- **HTML widgets:** pages for a key or the touch strip, in a folder `NAME.usrdeckweb`
- **Code for the widget Custom:** HTML, CSS and JavaScript to paste into the editor
- **Icon packs:** folders with SVG or PNG files

The code of everything in here has to be free and open source, under a license that the [Open Source Initiative](https://opensource.org/licenses) has approved. Pictures, sounds and icons can also be under a Creative Commons license, and those can have terms of their own.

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
| <img src="assets/marks/compiled.svg" alt="" width="16" height="16"> Compiled, not built by us | You download a finished program from its author. We link to the source, but cannot tell whether the program was made from it |
| <img src="assets/marks/problem.svg" alt="" width="16" height="16"> Problem found | Something is wrong with it. Do not install it for now |

## Structure

| | |
|---|---|
| `plugins/` | One folder for each plugin. It belongs to its author, under the license named there |
| `PLUGINS.md`, `REMOVED.md` | What is in the collection, and what is not any more. A script writes both |
| `tools/` | The scripts that check entries and write the catalogue |
| `tests/` | The tests of these scripts |
| `assets/` | The pictures of this page |

## At your own risk

Plugins in this repository come from their authors. usrutils does not make or support them and gives no guarantee for them. A native plugin is a program that runs with all rights of your user, so install only what you trust.

usrdeck and this collection are independent projects. They are not made, approved or supported by Elgato, Corsair or the makers of other devices, apps and services. Names of others are only used to say what something works with.

## License

The [MIT license](LICENSE) of this repository covers the scripts, texts and graphics that usrutils made for it. It does not cover the folders in `plugins/`, which keep the licenses of their authors, and it does not cover the usrdeck name and logo. For those, [all rights are reserved](assets/logo/LICENSE.txt).

usrdeck is part of [usrutils](https://github.com/usrutils).
