#!/usr/bin/env python3
"""Regression checks for the Mega Drive controls and image-backed phone UI."""
import re
import sys
from pathlib import Path

source = Path(sys.argv[1] if len(sys.argv) > 1 else "src/main.c").read_text(encoding="utf-8")
resources = Path(sys.argv[2] if len(sys.argv) > 2 else "res/resources.res").read_text(encoding="utf-8")

required = {
    "fixed movement step": "#define PLAYER_STEP 2",
    "phone contacts state": "STATE_PHONE_CONTACTS",
    "phone chat state": "STATE_PHONE_CHAT",
    "XGM2 menu music playback": "XGM2_play(menu_music);",
    "XGM2 menu music stop": "XGM2_stop();",
    "six-button X selection": "pressed&BUTTON_X",
    "C returns from chat": "pressed&BUTTON_C",
    "image-backed phone renderer": "VDP_drawImageEx(BG_B,&phone_ui",
    "high-priority phone image": "TILE_ATTR_FULL(PAL1,FALSE",
    "phone VRAM budget guard": "phone_ui.tileset->numTile",
    "phone user VRAM base": "TILE_USER_INDEX",
    "sprite VRAM boundary": "TILE_SPRITE_INDEX",
    "light-blue contact color": "RGB24_TO_VDPCOLOR(0x8DE8FF)",
    "light-blue contact palette": 'drawRussianTextWithPalette("> ЮКИ"',
    "Yuno hidden on phone": "YunoMeta_setVisible(FALSE)",
    "queued SAT DMA flushed at VBlank": "SYS_doVBlankProcess()",
    "Yuno restored on close": "YunoMeta_setVisible(TRUE)",
}
for label, token in required.items():
    if token not in source:
        raise SystemExit(f"FAIL: missing {label}")

for forbidden in (
    "RUN_SPEED", "runButton", "КНОПКА БЕГА", "cycleRunButton", "STATE_PAUSE",
    "phoneFillRect", "phonePatternTile", "phonePatternMap", "static void phoneTile",
):
    if forbidden in source:
        raise SystemExit(f"FAIL: obsolete speed selector or primitive phone code remains: {forbidden}")

play_start = source.index("else if(gameState==STATE_PLAYING)")
play_block = source[play_start:].split("else if(gameState==STATE_PHONE_CONTACTS)", 1)[0]
if not (
    play_block.index("VDP_setEnable(FALSE);")
    < play_block.index("YunoMeta_setVisible(FALSE);")
    < play_block.index("SPR_update();")
    < play_block.index("SYS_doVBlankProcess();")
    < play_block.index("drawPhoneContacts(TRUE);")
):
    raise SystemExit("FAIL: screen must be blanked before SAT commit and phone rendering")

phone_image = source.split("static bool drawPhoneImage(void)", 1)[1].split("static void drawPhoneContacts(bool initializePhone)", 1)[0]
if "VDP_setEnable(TRUE);" in phone_image:
    raise SystemExit("FAIL: phone image helper must not reveal a partially drawn phone")

contacts_block = source.split("static void drawPhoneContacts(bool initializePhone)", 1)[1].split("static void drawPhoneChat(void)", 1)[0]
if "if(initializePhone)" not in contacts_block or "if(!drawPhoneImage())" not in contacts_block:
    raise SystemExit("FAIL: phone artwork should only be initialized on phone entry")
if "VDP_clearTileMapRect(BG_A,(u16)(px+1),(u16)(py+2),14,9);" not in contacts_block:
    raise SystemExit("FAIL: returning to contacts must clear only the phone text rectangle")
if not (
    contacts_block.index("VDP_waitDMACompletion();")
    < contacts_block.index("VDP_setEnable(TRUE);")
):
    raise SystemExit("FAIL: phone display must be enabled only after initial phone UI is drawn")

chat_block = source.split("static void drawPhoneChat(void)", 1)[1].split("static void closePhone(void)", 1)[0]
if "drawPhoneImage(" in chat_block or "VDP_setEnable(FALSE);" in chat_block or "VDP_setEnable(TRUE);" in chat_block:
    raise SystemExit("FAIL: switching to chat must not reload the phone or blank the display")
if "VDP_clearTileMapRect(BG_A,(u16)(px+1),(u16)(py+2),14,9);" not in chat_block or "VDP_waitDMACompletion();" not in chat_block:
    raise SystemExit("FAIL: chat must update only the phone text rectangle")
if 'drawRussianTextWithPalette("НЕТ"' not in chat_block or 'drawRussianTextWithPalette("C: НАЗАД"' not in chat_block:
    raise SystemExit("FAIL: chat status and back hint must use the light-blue palette")

if source.count("if(pressed&BUTTON_START)closePhone();") != 2:
    raise SystemExit("FAIL: START must close the phone from contacts and chat")
if "drawPhoneContacts(TRUE);" not in source:
    raise SystemExit("FAIL: entering phone must initialize the phone image once")
if "drawPhoneContacts(FALSE);" not in source:
    raise SystemExit("FAIL: returning from chat must preserve the phone image")
if "else if(pressed&BUTTON_X)" not in source:
    raise SystemExit("FAIL: X must open the selected contact")
if "else if(pressed&BUTTON_C)" not in source:
    raise SystemExit("FAIL: C must return from chat to contacts")
if 'IMAGE phone_ui "phone_ui.png" BEST' not in resources:
    raise SystemExit("FAIL: phone image missing from resources.res")
menu_entry = source.split("static void enterMainMenuFromSplash(void)", 1)[1].split("\n}", 1)[0]
if "startMenuMusic();" not in menu_entry:
    raise SystemExit("FAIL: menu music must start when the main menu opens")

start_error = source.split("static void showYunoMetaError(", 1)[1].split("\n}", 1)[0]
if "startMenuMusic();" not in start_error:
    raise SystemExit("FAIL: menu music must restart after returning from the start-error screen")

start_branch = source.split("if(mainSelection==0)", 1)[1].split("\n                else", 1)[0]
if "stopMenuMusic();" not in start_branch or start_branch.index("stopMenuMusic();") > start_branch.index("result=startGame();"):
    raise SystemExit("FAIL: menu music must stop before game initialization")

if "static void startMenuMusic(void)" not in source or "XGM2_play(menu_music);" not in source:
    raise SystemExit("FAIL: XGM2 menu playback helper missing")
if "static void stopMenuMusic(void)" not in source or "XGM2_stop();" not in source:
    raise SystemExit("FAIL: XGM2 menu stop helper missing")
if 'XGM2 menu_music "menu_music.vgm"' not in resources:
    raise SystemExit("FAIL: menu VGM resource missing")

boot_sequence = source.split("int main(bool hardReset)", 1)[1].split("while(1)", 1)[0]
if "drawSplash();" not in boot_sequence or "startMenuMusic();" not in boot_sequence:
    raise SystemExit("FAIL: menu music must start at game boot")
if boot_sequence.index("drawSplash();") > boot_sequence.index("startMenuMusic();"):
    raise SystemExit("FAIL: menu music should start immediately after the opening screen is drawn")

if "VDP_drawText(" in source:
    raise SystemExit("FAIL: default-font/English screen text remains")

glyph_marker = "static const u8 ruGlyphRows[RU_GLYPH_COUNT][8]={"
if glyph_marker not in source:
    raise SystemExit("FAIL: Russian glyph table not found")
glyph_block = source.split(glyph_marker, 1)[1].split("};", 1)[0]
glyphs = re.findall(r"\{([0-9,]+)\}", glyph_block)
if len(glyphs) != 51:
    raise SystemExit(f"FAIL: expected 51 glyphs, found {len(glyphs)}")
for index, glyph in enumerate(glyphs):
    values = [v.strip() for v in glyph.split(",")]
    if len(values) != 8 or any(not v.isdigit() or not 0 <= int(v) <= 255 for v in values):
        raise SystemExit(f"FAIL: malformed 8x8 glyph at index {index}")

print("OK: fixed movement, image-backed phone, Russian font, X/C/START transitions, immediate menu music start/stop")
