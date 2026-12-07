# YUNO GASAI: BLOOD MOON

A Mega Drive / Genesis game prototype built with SGDK.

## Current flow

1. Static title splash with PRESS START.
2. Main menu with START and SETTINGS.
3. START opens a plain white playfield with Yuno.

## Current playable test scene

- Solid white background across the playfield.
- No room image, wall, floor, furniture, clock, time-of-day system, GIF or intro animation.
- Yuno can move freely in four directions with the D-pad.
- The configured RUN button increases movement speed.
- START opens the pause menu; B returns to the main menu.

The current small placeholder Yuno sprite is intentionally unchanged. A larger
character sprite, room art, time system, interactions, and audio are not part
of this test build yet.

## Music

The main menu plays looping background music (SGDK **XGM2** driver: YM2612 FM
plus an SN76489 PSG noise backbeat). The track stops automatically the moment you
press START to begin playing, and restarts when you return to the main menu (from
the pause menu or the settings).

- The menu track is generated at build time from `tools/generate_menu_music.py`,
  which writes `res/menu_music.vgm` (referenced from `res/resources.res` as
  `XGM2 menu_music "menu_music.vgm"`). The CI workflow regenerates and
  re-validates this file on every build, so the committed `res/menu_music.vgm`
  is just a cached copy.
- Edit the arrangement/voices in `tools/generate_menu_music.py` (or drop in your
  own `res/menu_music.vgm`) and rebuild. `tools/validate_menu_music.py` checks
  the file before SGDK conversion.

### About the track

The generated loop is a **simplified, chip-native first-pass arrangement** of the
song's opening figure (YM2612 + PSG register writes only — no MP3/PCM master
stream is embedded). It is not a note-for-note transcription and contains no
copyrighted audio file.

## Build and download

GitHub Actions builds SGDK with the Marsdev toolchain. A successful run
publishes the ROM, checksum and MD.emu ZIP as workflow artifacts.

Expected ROM output: `out/rom.bin`.

A successful build still needs an emulator play-test before it can be called tested.
