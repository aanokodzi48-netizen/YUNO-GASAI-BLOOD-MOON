#!/usr/bin/env python3
"""Validate the generated Mega Drive VGM music resource before SGDK conversion."""
from pathlib import Path
import struct
import sys

path = Path(sys.argv[1] if len(sys.argv) > 1 else 'res/menu_music.vgm')
data = path.read_bytes()
if len(data) < 0x101 or data[:4] != b'Vgm ':
    raise SystemExit('FAIL: missing/short VGM header')
version = struct.unpack_from('<I', data, 0x08)[0]
eof = struct.unpack_from('<I', data, 0x04)[0] + 4
loop_rel = struct.unpack_from('<I', data, 0x1C)[0]
loop_samples = struct.unpack_from('<I', data, 0x20)[0]
total_samples = struct.unpack_from('<I', data, 0x18)[0]
sn_clock = struct.unpack_from('<I', data, 0x0C)[0] & 0x3FFFFFFF
ym_clock = struct.unpack_from('<I', data, 0x2C)[0] & 0x3FFFFFFF
data_rel = struct.unpack_from('<I', data, 0x34)[0]
data_start = (0x34 + data_rel) if data_rel else 0x40
loop_start = 0x1C + loop_rel
if eof != len(data):
    raise SystemExit(f'FAIL: VGM EOF size mismatch ({eof} != {len(data)})')
if version < 0x150 or data_start < 0x40 or data_start >= len(data):
    raise SystemExit('FAIL: invalid VGM version/data offset')
if not (0 < total_samples and 0 < loop_samples <= total_samples):
    raise SystemExit('FAIL: invalid VGM total/loop sample count')
if struct.unpack_from('<I', data, 0x24)[0] != 60:
    raise SystemExit('FAIL: expected 60 Hz NTSC VGM timing')
if struct.unpack_from('<H', data, 0x28)[0] != 0x0009 or data[0x2A] != 0x10:
    raise SystemExit('FAIL: SN76489 feedback/shift-register settings do not match Mega Drive')
if not (data_start <= loop_start < len(data)):
    raise SystemExit('FAIL: invalid VGM loop pointer')
if sn_clock != 3579545 or ym_clock != 7670454:
    raise SystemExit(f'FAIL: unexpected Mega Drive clocks SN={sn_clock}, YM={ym_clock}')

pos = data_start
wait_samples = 0
allowed = {0x50, 0x52, 0x53, 0x61, 0x62, 0x63, 0x66}
commands = {k: 0 for k in allowed}
end_seen = False
while pos < len(data):
    cmd = data[pos]
    pos += 1
    if cmd not in allowed:
        raise SystemExit(f'FAIL: unsupported VGM command 0x{cmd:02X} at 0x{pos-1:X}')
    commands[cmd] += 1
    if cmd == 0x50:
        if pos + 1 > len(data):
            raise SystemExit('FAIL: truncated SN write')
        pos += 1
    elif cmd in (0x52, 0x53):
        if pos + 2 > len(data):
            raise SystemExit('FAIL: truncated YM write')
        pos += 2
    elif cmd == 0x61:
        if pos + 2 > len(data):
            raise SystemExit('FAIL: truncated wait')
        wait_samples += struct.unpack_from('<H', data, pos)[0]
        pos += 2
    elif cmd == 0x62:
        wait_samples += 735
    elif cmd == 0x63:
        wait_samples += 882
    elif cmd == 0x66:
        end_seen = True
        if pos != len(data):
            raise SystemExit('FAIL: bytes remain after VGM end marker')
        break
if not end_seen:
    raise SystemExit('FAIL: VGM end marker missing')
if commands[0x52] < 50 or commands[0x53] == 0 or commands[0x50] == 0:
    raise SystemExit('FAIL: expected YM2612 ports 0/1 and SN76489 music data')
if abs(wait_samples - total_samples) > 2:
    raise SystemExit(f'FAIL: wait duration mismatch ({wait_samples} != {total_samples})')
if loop_samples != total_samples or loop_start != data_start:
    raise SystemExit('FAIL: expected a full-track loop from the VGM data start')
if total_samples < 44100 * 15:
    raise SystemExit('FAIL: the opening-riff loop is unexpectedly short')
if commands[0x50] < 30:
    raise SystemExit('FAIL: the SN76489 backbeat is missing')
print(f'OK: {path} VGM {version:08X}, {len(data)} bytes, {total_samples/44100:.2f}s loop, YM2612+SN76489')
