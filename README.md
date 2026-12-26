# melodyne-mcp

**Let your AI agent move one note in Melodyne while you keep working.**

![One melody note raised from A5 to B5 inside a full mix](note.png)

You ask Claude to raise one note. It opens the song, finds the note, drags it and exports the file. Melodyne stays in the background: your mouse, your keyboard and the app you are using are left alone.

## Set up

You need a Mac, Python 3.10 or newer, Xcode command line tools, and your own copy of Melodyne 5. The free 30-day trial works.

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

We also used it to test Melodyne on six notes inside a full band. It showed two of them as separate notes. The numbers are in [note-edit-bench](https://github.com/technoob05/note-edit-bench).

## Limits

- It sends window events through private macOS interfaces, so a macOS update can break it.
- The export window is found by its size in Melodyne 5.4.2. Other versions may need a small change.
- Export passes through your Documents folder, then moves the file to the path you gave.
- The agent reads pitches from the picture. Check the note name in the toolbar before you export.
- It does not activate Melodyne or change your license.

## Thanks

The background control follows ideas from [Cua Driver](https://github.com/trycua/cua/tree/main/libs/cua-driver), [yabai](https://github.com/koekeishiya/yabai) and [AltTab](https://github.com/lwouis/alt-tab-macos). If you want to control any Mac app, use Cua Driver. We searched GitHub and the web on 26 December 2026 and did not find another MCP server for Melodyne.

This project is not connected to Celemony. Melodyne is their trademark. MIT license.
