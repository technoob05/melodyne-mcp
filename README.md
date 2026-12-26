<p align="center"><img src="assets/banner.svg" width="100%" alt="melodyne-mcp: a small robot stands backstage and pulls one note up by a rope. Your agent moves one note. Your mouse stays yours."></p>

<p align="center">
  <a href="https://github.com/technoob05/melodyne-mcp/actions/workflows/tests.yml"><img src="https://github.com/technoob05/melodyne-mcp/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="https://github.com/technoob05/melodyne-mcp/releases"><img src="https://img.shields.io/github/v/release/technoob05/melodyne-mcp?color=ff4f9a" alt="release"></a>
  <img src="https://img.shields.io/badge/macOS-Melodyne%205-46265c" alt="macOS with Melodyne 5">
  <img src="https://img.shields.io/badge/python%20packages-none-2fb3a6" alt="no Python packages to install">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-MIT-2a1230" alt="MIT licence"></a>
</p>

<p align="center">
  <a href="#set-up">Set up</a> · <a href="#tools">Tools</a> · <a href="#what-we-checked">What we checked</a> · <a href="#limits">Limits</a>
</p>

**Ask Claude to raise one note. It opens the song in Melodyne, finds the note if Melodyne shows it, drags it, checks the new pitch and exports a new file, while you keep working in another app.**

Melodyne stays in the background. Clicks and keys go to Melodyne only, so your mouse, your keyboard and the window in front stay yours. We tested this with Chrome and VS Code in front.

<p align="center"><a href="https://cdn.jsdelivr.net/gh/technoob05/melodyne-mcp@media/melodyne-mcp-cut-1.mp4"><img src="assets/demo.gif" width="100%" alt="You type: raise this A to a B. The note is found in Melodyne, played before, dragged up, and played after. Your mouse stays yours."></a></p>

<p align="center"><b><a href="https://cdn.jsdelivr.net/gh/technoob05/melodyne-mcp@media/melodyne-mcp-cut-1.mp4">Hear it: 13 seconds, sound on</a></b> · <a href="https://cdn.jsdelivr.net/gh/technoob05/melodyne-mcp@media/melodyne-mcp-film-1.mp4">The full story, 69 seconds</a><br>
<sub>Recorded from a real run and cut short. The whole job took about 40 seconds. The voice in the long film is made with AI.</sub></p>

<p align="center"><img src="assets/steps.svg" width="100%" alt="1. You ask in words. 2. It pulls the note, out of sight. 3. You get a new file."></p>

## Set up

You need a Mac, Python 3.10 or newer, Xcode command line tools, and your own copy of Melodyne 5. We tested it with the free 30-day trial in the Studio edition.

```bash
git clone https://github.com/technoob05/melodyne-mcp
cd melodyne-mcp
swiftc -O mel.swift -o mel
claude mcp add melodyne -- python3 "$PWD/server.py"
```

In System Settings > Privacy & Security, allow Accessibility and Screen Recording for the app that runs your agent. Then open Melodyne and ask:

> Open song.wav in Melodyne, use Polyphonic Sustain, raise the A5 at the start of bar 3 by two semitones, and export it to fixed.wav.

## Tools

| Tool | What it does |
|---|---|
| `open_audio` | opens a file without bringing Melodyne to the front |
| `set_algorithm` | detects the notes again, for example with Polyphonic Sustain |
| `look` | returns a picture of the window |
| `click`, `drag` | selects a note, moves it, scrolls |
| `undo` | takes back the last edit |
| `export` | writes a WAV and never overwrites a file |
| `status` | lists open windows and buttons |

## What we checked

One Mac, macOS 26.5.2, Melodyne 5.4.2 Studio trial, 26 December 2026. We made the same edit twice, and the two exported files matched closely: the difference was 85.8 dB below the music. Chrome or VS Code stayed in front the whole time.

We also used it to test Melodyne on six melody notes inside a full band. It showed two of them as separate notes. The numbers are in [note-edit-bench](https://github.com/technoob05/note-edit-bench).

## Limits

- It sends window events through private macOS interfaces, so a macOS update can break it.
- The export window is found by its size in Melodyne 5.4.2. Other versions may need a small change.
- Export passes through your Documents folder, then moves the file to the path you gave.
- The agent reads pitches from the picture. Check the note name in the toolbar before you export.
- It does not activate Melodyne or change your license.
- When the trial opens as the small player edition, notes cannot be split. In Melodyne, open Help > License, choose Change editions and select Melodyne 5 studio.

## Thanks

The background control follows ideas from [Cua Driver](https://github.com/trycua/cua/tree/main/libs/cua-driver), [yabai](https://github.com/koekeishiya/yabai) and [AltTab](https://github.com/lwouis/alt-tab-macos). For other Mac apps, look at Cua Driver. We searched GitHub and the web on 26 December 2026 and did not find another MCP server for Melodyne.

This project is not connected to Celemony. Melodyne is their trademark. MIT license.
