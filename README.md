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
  <a href="https://deck.usrutils.org">Website</a> ·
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

## Structure

| | |
|---|---|
| `plugins/` | One folder for each plugin. It belongs to its author, under the license named there |
| `assets/` | The pictures of this page |

## At your own risk

Plugins in this repository come from their authors. usrutils does not make or support them and gives no guarantee for them. A native plugin is a program that runs with all rights of your user, so install only what you trust.

usrdeck and this collection are independent projects. They are not made, approved or supported by Elgato, Corsair or the makers of other devices, apps and services. Names of others are only used to say what something works with.

## License

The [MIT license](LICENSE) of this repository covers the scripts, texts and graphics that usrutils made for it. It does not cover the folders in `plugins/`, which keep the licenses of their authors, and it does not cover the usrdeck name and logo. For those, [all rights are reserved](assets/logo/LICENSE.txt).

usrdeck is part of [usrutils](https://github.com/usrutils).
