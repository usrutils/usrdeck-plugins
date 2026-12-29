<!--
SPDX-FileCopyrightText: 2026 usrutils
SPDX-License-Identifier: MIT

A script writes this file at each merge. Do not edit it: tools/catalogue.py
-->

# Plugins

What the marks mean, how to install something, and what to look out for is in the [README](README.md). Everything in here comes from its author, and usrutils gives no guarantee for it.

3 entries so far. What usrdeck brings itself is [at the end](#comes-with-usrdeck).

## Time and weather

| | |
|---|---|
| <img src="plugins/moon/preview.png" alt="" width="300"> | **[Moon](plugins/moon)** 1.0 by [usrutils](https://github.com/usrutils)<br>The moon as it looks tonight, with the name of its phase.<br>HTML widget · Linux (tested), Windows · usrdeck 1-rw or newer · MIT<br><img src="assets/marks/listed.svg" alt="" width="14" height="14"> Listed |
| <img src="plugins/year/preview.png" alt="" width="300"> | **[Year](plugins/year)** 1.0 by [TRC-Loop](https://github.com/TRC-Loop)<br>Shows how much of the day, the month or the year is over.<br>HTML widget · Linux (tested), Windows · usrdeck 1-rw or newer · MIT<br><img src="assets/marks/listed.svg" alt="" width="14" height="14"> Listed |

## Fun

| | |
|---|---|
| <img src="plugins/dice/preview.png" alt="" width="300"> | **[Dice](plugins/dice)** 1.0 by [usrutils](https://github.com/usrutils)<br>Rolls a die on a key or the strip, with 2 to 100 sides. Widgets can ask it for a number too.<br>Native plugin · Linux (tested), Windows · usrdeck 1-rw or newer · MIT<br>Needs python3<br>Runs with all rights of your user<br><img src="assets/marks/listed.svg" alt="" width="14" height="14"> Listed |

## Comes with usrdeck

These plugins are a part of usrdeck and made by usrutils. There is nothing to install, and you find their actions in the editor. If you have removed one, `usrdeckctl plugin add ID` puts it back without a download, for example with `weather` as the ID.

| | |
|---|---|
| <img src="plugins/discord/preview.png" alt="" width="300"> | **[Controls for Discord](plugins/discord)** by [usrutils](https://github.com/usrutils)<br>Mutes you, changes volumes and shows who is in your voice channel.<br>Part of usrdeck · Linux, Windows · usrdeck 1-rw or newer · EUPL-1.2<br>Needs the Discord app<br>Needs a Discord account and an application that you register with Discord yourself.<br>Uses `discord.com`: Signs you in when you press Connect, renews the sign-in and ends it when you sign out<br>[Guide](https://deck.usrutils.org/guide/discord/), [source](https://github.com/usrutils/usrdeck/tree/5303548132a13193744c4ecad15c18d285dd46f02fbd83f8aaee069cda8bb052/crates/discord)<br><img src="assets/marks/included.svg" alt="" width="14" height="14"> Comes with usrdeck, nothing to install |
| <img src="plugins/openxlr/preview.png" alt="" width="300"> | **[Controls for OpenXLR](plugins/openxlr)** by [usrutils](https://github.com/usrutils)<br>Volumes, mutes, outputs and the soundboard of the mixer OpenXLR.<br>Part of usrdeck · Linux · usrdeck 1-rw or newer · EUPL-1.2<br>Needs OpenXLR with openxlr-control<br>[Guide](https://deck.usrutils.org/guide/openxlr/), [source](https://github.com/usrutils/usrdeck/tree/5303548132a13193744c4ecad15c18d285dd46f02fbd83f8aaee069cda8bb052/crates/builtin/src/openxlr)<br><img src="assets/marks/included.svg" alt="" width="14" height="14"> Comes with usrdeck, nothing to install |
| <img src="plugins/spotify/preview.png" alt="" width="300"> | **[Controls for Spotify](plugins/spotify)** by [usrutils](https://github.com/usrutils)<br>Shows what the Spotify app plays, and controls it from keys, dials and the touch strip.<br>Part of usrdeck · Linux, Windows · usrdeck 1-rw or newer · EUPL-1.2<br>Needs the Spotify app<br>The Spotify app needs its own account. usrdeck does not ask for it.<br>Uses any server: Loads the picture of the cover. The player names the address<br>[Guide](https://deck.usrutils.org/guide/spotify/), [source](https://github.com/usrutils/usrdeck/tree/5303548132a13193744c4ecad15c18d285dd46f02fbd83f8aaee069cda8bb052/crates/builtin/src/player)<br><img src="assets/marks/included.svg" alt="" width="14" height="14"> Comes with usrdeck, nothing to install |
| <img src="plugins/tidal/preview.png" alt="" width="300"> | **[Controls for Tidal](plugins/tidal)** by [usrutils](https://github.com/usrutils)<br>Shows what a Tidal app plays, and controls it from keys, dials and the touch strip.<br>Part of usrdeck · Linux, Windows · usrdeck 1-rw or newer · EUPL-1.2<br>Needs the Tidal app on Windows, or TIDAL Hi-Fi or High Tide on Linux<br>The app for Tidal needs its own account. usrdeck does not ask for it.<br>Uses any server: Loads the picture of the cover. The player names the address<br>[Guide](https://deck.usrutils.org/guide/tidal/), [source](https://github.com/usrutils/usrdeck/tree/5303548132a13193744c4ecad15c18d285dd46f02fbd83f8aaee069cda8bb052/crates/builtin/src/player)<br><img src="assets/marks/included.svg" alt="" width="14" height="14"> Comes with usrdeck, nothing to install |
| <img src="plugins/weather/preview.png" alt="" width="300"> | **[Weather](plugins/weather)** by [usrutils](https://github.com/usrutils)<br>The weather at a place that you choose: now, the next hours and the next days.<br>Part of usrdeck · Linux, Windows · usrdeck 1-rw or newer · EUPL-1.2<br>Needs no account. The free service of Open-Meteo is only for non-commercial use.<br>Uses `api.open-meteo.com`: Gets the weather for the coordinates of your place, rounded to about a kilometer<br>Uses `geocoding-api.open-meteo.com`: Finds places while you type a name<br>[Guide](https://deck.usrutils.org/guide/weather/), [source](https://github.com/usrutils/usrdeck/tree/5303548132a13193744c4ecad15c18d285dd46f02fbd83f8aaee069cda8bb052/crates/weather)<br><img src="assets/marks/included.svg" alt="" width="14" height="14"> Comes with usrdeck, nothing to install |
