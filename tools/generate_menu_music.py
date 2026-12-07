#!/usr/bin/env python3
"""Generate the first chip-native Mega Drive arrangement for the menu.

The note contour and tempo are adapted from the user-provided recording; this
is a simplified first-pass arrangement rather than a note-for-note transcription.
It contains only YM2612 FM and SN76489 PSG register writes (no MP3/PCM stream).
"""
from __future__ import annotations
import struct
import sys
from pathlib import Path

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else 'res/menu_music.vgm')
BPM = 115.0
BARS = 8
TICKS_PER_BAR = 32
SAMPLE_RATE = 44100
YM_CLOCK = 7670454
SN_CLOCK = 3579545

events: list[tuple[int, int, bytes]] = []
seq = 0

def add_event(tick: int, payload: bytes, order: int = 0) -> None:
    global seq
    events.append((tick, order * 100000 + seq, payload))
    seq += 1

def ym_write(tick: int, logical_channel: int, reg: int, value: int, order: int = 1) -> None:
    port = 0 if logical_channel < 3 else 1
    local = logical_channel if logical_channel < 3 else logical_channel - 3
    add_event(tick, bytes((0x52 if port == 0 else 0x53, reg + local, value & 0xFF)), order)

def key_code(ch: int) -> int:
    return (0, 1, 2, 4, 5, 6)[ch]

def ym_key(tick: int, ch: int, value: int, order: int = 1) -> None:
    add_event(tick, bytes((0x52, 0x28, value & 0xFF)), order)

def midi_hz(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))

def ym_freq(note: int) -> tuple[int, int]:
    hz = midi_hz(note)
    for block in range(1, 8):
        fnum = int(round(hz * 144.0 * (2 ** 20) / (YM_CLOCK * (2 ** block))))
        if 512 <= fnum <= 1023:
            return fnum, block
    block = 7
    fnum = int(round(hz * 144.0 * (2 ** 20) / (YM_CLOCK * (2 ** block))))
    return max(1, min(2047, fnum)), block

def fm_note(ch: int, start: int, duration: int, note: int) -> None:
    fnum, block = ym_freq(note)
    ym_write(start, ch, 0xA4, ((block & 7) << 3) | ((fnum >> 8) & 7), 2)
    ym_write(start, ch, 0xA0, fnum & 0xFF, 2)
    ym_key(start, ch, 0xF0 | key_code(ch), 3)
    ym_key(start + duration, ch, key_code(ch), 0)

def sn_write(tick: int, value: int, order: int = 1) -> None:
    add_event(tick, bytes((0x50, value & 0xFF)), order)

def psg_period(note: int) -> int:
    return max(1, min(1023, int(round(SN_CLOCK / (32.0 * midi_hz(note))))))

def psg_note(ch: int, start: int, duration: int, note: int, attenuation: int = 8) -> None:
    p = psg_period(note)
    sn_write(start, 0x80 | (ch << 5) | (p & 0x0F), 2)
    sn_write(start, (p >> 4) & 0x3F, 2)
    sn_write(start, 0x90 | (ch << 5) | max(0, min(15, attenuation)), 3)
    sn_write(start + duration, 0x90 | (ch << 5) | 0x0F, 0)

def setup_fm_channel(ch: int, patch: dict) -> None:
    for slot in range(4):
        off = slot * 4
        ym_write(0, ch, 0x30 + off, patch['mul'][slot])
        ym_write(0, ch, 0x40 + off, patch['tl'][slot])
        ym_write(0, ch, 0x50 + off, patch['ar'][slot])
        ym_write(0, ch, 0x60 + off, patch['dr'][slot])
        ym_write(0, ch, 0x70 + off, patch['sr'][slot])
        ym_write(0, ch, 0x80 + off, patch['slrr'][slot])
        ym_write(0, ch, 0x90 + off, 0x00)
    ym_write(0, ch, 0xB0, ((patch['fb'] & 7) << 3) | (patch['alg'] & 7))
    ym_write(0, ch, 0xB4, 0xC0)

LEAD = dict(mul=[0x01, 0x02, 0x04, 0x01], tl=[0x00, 0x18, 0x22, 0x2C],
            ar=[0x1F]*4, dr=[0x08,0x0A,0x0C,0x08], sr=[0x04]*4,
            slrr=[0x18]*4, fb=5, alg=7)
PAD = dict(mul=[0x01, 0x01, 0x02, 0x01], tl=[0x16, 0x1C, 0x10, 0x00],
           ar=[0x12]*4, dr=[0x05]*4, sr=[0x02]*4,
           slrr=[0x28]*4, fb=3, alg=4)
BASS = dict(mul=[0x01, 0x01, 0x01, 0x01], tl=[0x00, 0x7F, 0x7F, 0x7F],
            ar=[0x1F]*4, dr=[0x04]*4, sr=[0x00]*4,
            slrr=[0x08]*4, fb=1, alg=7)
COUNTER = dict(mul=[0x01, 0x02, 0x03, 0x01], tl=[0x08, 0x1C, 0x24, 0x28],
               ar=[0x1F]*4, dr=[0x06]*4, sr=[0x02]*4,
               slrr=[0x18]*4, fb=4, alg=7)

add_event(0, bytes((0x52, 0x22, 0x00)), 1)
add_event(0, bytes((0x52, 0x27, 0x00)), 1)
add_event(0, bytes((0x52, 0x2B, 0x00)), 1)
for c, patch in [(0, LEAD), (1, PAD), (2, BASS), (3, COUNTER)]:
    setup_fm_channel(c, patch)
for val in (0x9F, 0xBF, 0xDF, 0xFF):
    add_event(0, bytes((0x50, val)), 1)
sn_write(0, 0xE4, 1)

# Actual opening guitar figure from the song's tablature:
# two riff bars repeated twice, then two palm-muted bars repeated twice.
RIFF = [
    ('----4===--6===7=x-6=x-4===--6===',
     '0-0-4===--6===7=x-6=x-4===0-6===',
     '--------------------------------'),
    ('----4===--6===--7=====6=----4===',
     '0-0-4===--6===0-7=====6=0-0-4===',
     '--------------------------------'),
]
CHUG = [
    ('0-0-0-0---0-0---0-0-0-0-0-0-0-',
     '0-0-0-0---0-0---0-0-0-0-0-0-0-',
     '--------------------------------'),
    ('0-0-0-0---0-0---0-0-0-0-0-1=1=',
     '0-0-0-0---0-0---0-0-0-0-0-0-0-',
     '----------------------------3=3='),
]
TAB_BARS = [RIFF[0], RIFF[1], RIFF[0], RIFF[1],
            CHUG[0], CHUG[1], CHUG[0], CHUG[1]]

def add_tab_row(row, open_note, bar_start, channel):
    row = row.ljust(TICKS_PER_BAR, '-')
    i = 0
    while i < TICKS_PER_BAR:
        if row[i].isdigit():
            fret = int(row[i])
            duration = 1
            while i + duration < TICKS_PER_BAR and row[i + duration] == '=':
                duration += 1
            note = open_note + fret
            if channel == 0:
                fm_note(0, bar_start + i, duration, note + 24)
            elif channel == 1:
                fm_note(1, bar_start + i, duration, note + 12)
            elif channel == 2:
                fm_note(2, bar_start + i, duration, note)
            else:
                fm_note(3, bar_start + i, duration, note + 12)
        i += 1

# Tab string pitches: A2 (5th string), D2 (6th), and D3 (4th string).
for bar, (a_row, d_low_row, d_mid_row) in enumerate(TAB_BARS):
    bar_start = bar * TICKS_PER_BAR
    add_tab_row(a_row, 45, bar_start, 0)
    add_tab_row(a_row, 45, bar_start, 1)
    add_tab_row(d_low_row, 38, bar_start, 2)
    add_tab_row(d_mid_row, 50, bar_start, 3)

    # A steady, restrained SN76489 noise backbeat under the tabbed riff.
    for beat in range(4):
        t = bar_start + beat * 8
        if beat in (0, 2):
            sn_write(t, 0xE4, 2)
            sn_write(t, 0xF9, 3)
        else:
            sn_write(t, 0xE7, 2)
            sn_write(t, 0xFC, 3)
        sn_write(t + 1, 0xFF, 0)

end_tick = BARS * TICKS_PER_BAR
for ch in range(4):
    ym_key(end_tick, ch, key_code(ch), 0)
for ch in range(3):
    sn_write(end_tick, 0x90 | (ch << 5) | 0x0F, 0)
sn_write(end_tick, 0xFF, 0)

setup_and_track = []
last_sample = 0
samples_per_tick_num = SAMPLE_RATE * 60.0 / (BPM * 8.0)
events.sort(key=lambda e: (e[0], e[1]))
for tick, _, payload in events:
    target_sample = int(round(tick * samples_per_tick_num))
    wait = target_sample - last_sample
    while wait > 0:
        chunk = min(wait, 65535)
        setup_and_track.extend((0x61, chunk & 0xFF, (chunk >> 8) & 0xFF))
        wait -= chunk
    setup_and_track.extend(payload)
    last_sample = target_sample

track_samples = int(round(end_tick * samples_per_tick_num))
header = bytearray(0x100)
header[0:4] = b'Vgm '
struct.pack_into('<I', header, 0x08, 0x00000171)
struct.pack_into('<I', header, 0x0C, SN_CLOCK)
struct.pack_into('<I', header, 0x18, track_samples)
struct.pack_into('<I', header, 0x1C, 0x100 - 0x1C)
struct.pack_into('<I', header, 0x20, track_samples)
struct.pack_into('<I', header, 0x24, 60)
struct.pack_into('<H', header, 0x28, 0x0009)
header[0x2A] = 0x10
header[0x2B] = 0x00
struct.pack_into('<I', header, 0x2C, YM_CLOCK)
struct.pack_into('<I', header, 0x34, 0xCC)
body = bytes(setup_and_track) + b'\x66'
struct.pack_into('<I', header, 0x04, len(header) + len(body) - 4)
OUT.write_bytes(header + body)
print(f'Wrote {OUT} ({OUT.stat().st_size} bytes), duration={track_samples/SAMPLE_RATE:.2f}s, loop={track_samples/SAMPLE_RATE:.2f}s')
