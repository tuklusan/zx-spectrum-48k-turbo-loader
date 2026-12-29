#!/usr/bin/env python3
"""Build a ZX Spectrum 48K turbo-loader tape (TZX).

(C) 2026 SANYALnet Labs. MIT licence: see LICENSE.

    python3 build_tape.py                  # placeholder Horace demo tape
    python3 build_tape.py --screen my.scr --game my.bin \
        --game-addr 32768 --entry 32768 -o my-game.tzx

The tape has four parts:
  1. BASIC initial loader   (standard speed)
  2. turbo loader CODE      (standard speed, loads at 65024)
  3. SCREEN$ block          (turbo speed)
  4. game code block        (turbo speed)
The BASIC loader starts the turbo loader, which loads parts 3 and 4
and jumps to the game entry point.

Timings: pilot 2042 T-states x 494, sync 875/613, zero bit
428+428, one bit 855+855, about twice cassette speed. Each turbo
block is the stored bytes plus one XOR checksum byte, with no
separate flag byte. Loader source: src/turbo_loader.asm.

Why TZX and not TAP: a TAP file cannot store tape timings, so it
cannot describe a turbo block. TZX turbo blocks (ID 0x11) carry the
pulse timings. Fuse and most other emulators play them as-is; for
real hardware, play the TZX through a tape player or a TZXduino-
style device into the EAR socket.

The loader lives at 65024-65466 (0xFE00-0xFFBA) while it runs, so
the screen and game blocks must not overwrite that area. BASIC does
CLEAR 24500 by default, putting its stack just below the placeholder
game; use --clear if your game sits elsewhere, keeping the stack
clear of the game block.

No packages needed beyond Python 3.
"""
import argparse
import functools
import operator
import struct
import sys
from pathlib import Path

import placeholder_payload

# --- Tape timings, T-states. The loader constants in
# --- src/turbo_loader.asm are tuned for exactly these.
PILOT_PULSE = 2042
PILOT_COUNT = 494
SYNC1_PULSE = 875
SYNC2_PULSE = 613
ZERO_PULSE = 428        # a 0 bit is two of these (standard: 855)
ONE_PULSE = 855         # a 1 bit is two of these (standard: 1710)

LOADER_ADDR = 65024     # 0xFE00
ENTRY_OFFSET = 0x32     # entry address inside the JP at 0xFE31
GAME_TABLE_OFFSET = 0x83    # game length/address at 0xFE83
SCREEN_TABLE_OFFSET = 0x89  # SCREEN$ length/address at 0xFE89

# Assembled from src/turbo_loader.asm with pasmo. To rebuild after editing
# the assembly:  pasmo src/turbo_loader.asm turbo_loader.bin
# then either pass --loader turbo_loader.bin or paste its hex here.
LOADER_HEX = (
    'ed7362fec300ffa7cded05d0a7c3ed05e1c105280bc5e505000000e1c1c308ff00000000'
    '0000ed7b62fefd213a5ced56fbc300600000000000000000000000000000000000000000'
    '000000000000000000000000000000000000000000000000000000000000000000000000'
    '00000000000000000000000000000000000000000000001b9eb55f0000001b0040000000'
    '000000000000000000000000000000000000000000000000000000000000000000000000'
    '000000000000000000000000000000000000000000000000000000000000000000000000'
    '000000000000000000000000000000000000000000000000000000000000000000000000'
    '0000000031ffff218ffe0602c511faff19e55e2356234e2346c5dde1f33e0fd3fedbfe1f'
    'e620f6064fbfc298ffcde70530f82e1810fe2d20fbcde30530ec26c42e00069ccde30530'
    'e13ec6b830df2420f106c9cde70530d278fed430f4cde705303a79ee034f260006b01808'
    'dd7500dd231b06b22e01cd07fe30213ec2b8cb1506b0d272ff7cad677ab320e07cb7200c'
    'c310fec208ffed56fbc325f621b4ffcda0ff18fec5d5e50604cd440ee17eb72804d72318'
    'f8d1c1c94c442045525200'
)


def xor_checksum(data):
    return functools.reduce(operator.xor, data, 0)


def standard_block(flag, data):
    """One Spectrum tape block: flag byte, data, XOR checksum."""
    raw = bytes([flag]) + data
    return raw + bytes([xor_checksum(raw)])


def header(kind, name, length, param1, param2=32768):
    return standard_block(
        0, struct.pack('<B10sHHH', kind, name.encode().ljust(10, b' '),
                       length, param1, param2))


def tzx_standard(pause_ms, block):
    return b'\x10' + struct.pack('<HH', pause_ms, len(block)) + block


def tzx_turbo(pause_ms, data):
    """TZX ID 0x11 turbo block: data plus XOR checksum."""
    raw = data + bytes([xor_checksum(data)])
    head = struct.pack('<HHHHHHBH', PILOT_PULSE, SYNC1_PULSE, SYNC2_PULSE,
                       ZERO_PULSE, ONE_PULSE, PILOT_COUNT, 8, pause_ms)
    return b'\x11' + head + len(raw).to_bytes(3, 'little') + raw


def basic_loader(clear_addr):
    """10 BORDER 0: PAPER 0: INK 7: BRIGHT 0: CLEAR <clear>:
          LOAD ""CODE : RANDOMIZE USR 65024"""
    def num(n):
        return str(n).encode() + b'\x0e\x00\x00' + struct.pack('<H', n) + b'\x00'
    line = (b'\xe7' + num(0) + b':'              # BORDER 0
            b'\xda' + num(0) + b':'              # PAPER 0
            b'\xd9' + num(7) + b':'              # INK 7
            b'\xdc' + num(0) + b':'              # BRIGHT 0
            b'\xfd' + num(clear_addr) + b':'     # CLEAR
            b'\xef""\xaf:'                       # LOAD ""CODE
            b'\xf9\xc0' + num(LOADER_ADDR) + b'\r')  # RANDOMIZE USR 65024
    return struct.pack('>H', 10) + struct.pack('<H', len(line)) + line


def patch_loader(loader, screen_addr, screen_len, game_addr, game_len, entry):
    if len(loader) != 443 or loader[0x31] != 0xC3:
        raise ValueError('Loader binary is not the 443-byte FE00 loader; '
                         'reassemble src/turbo_loader.asm')
    loader = bytearray(loader)
    struct.pack_into('<HH', loader, SCREEN_TABLE_OFFSET, screen_len, screen_addr)
    struct.pack_into('<HH', loader, GAME_TABLE_OFFSET, game_len, game_addr)
    struct.pack_into('<H', loader, ENTRY_OFFSET, entry)
    return bytes(loader)


def check_layout(screen_addr, screen_len, game_addr, game_len, entry, clear_addr):
    def overlaps(a, alen, b, blen):
        return a < b + blen and b < a + alen
    if overlaps(screen_addr, screen_len, LOADER_ADDR, 443):
        raise ValueError('SCREEN$ would overwrite the turbo loader at 65024')
    if overlaps(game_addr, game_len, LOADER_ADDR, 443):
        raise ValueError('Game would overwrite the turbo loader at 65024; '
                         'it must end at or before 65024')
    if game_addr + game_len > 65536 or screen_addr + screen_len > 65536:
        raise ValueError('Block runs past the top of 48K RAM (65535)')
    if game_addr <= clear_addr < game_addr + game_len:
        print(f'warning: CLEAR {clear_addr} puts the BASIC stack inside '
              f'the game block; the entry jump restores that stack',
              file=sys.stderr)
    if not game_addr <= entry < game_addr + game_len:
        print(f'warning: entry {entry} is outside the game block '
              f'{game_addr}-{game_addr + game_len - 1}', file=sys.stderr)


def build(screen, screen_addr, game, game_addr, entry, loader, clear_addr):
    check_layout(screen_addr, len(screen), game_addr, len(game), entry,
                 clear_addr)
    loader = patch_loader(loader, screen_addr, len(screen),
                          game_addr, len(game), entry)
    basic = basic_loader(clear_addr)
    blocks = [
        tzx_standard(500, header(0, 'TURBO', len(basic), 10, len(basic))),
        tzx_standard(1000, standard_block(255, basic)),
        tzx_standard(500, header(3, 'LOADER', len(loader), LOADER_ADDR)),
        tzx_standard(1000, standard_block(255, loader)),
        tzx_turbo(0, screen),
        tzx_turbo(1000, game),
    ]
    return b'ZXTape!\x1a\x01\x14' + b''.join(blocks)


def load_time_seconds(screen, game):
    """Rough playing time of the two turbo blocks, pilot included."""
    tstates = 0
    for data in (screen, game):
        tstates += PILOT_COUNT * PILOT_PULSE + SYNC1_PULSE + SYNC2_PULSE
        ones = sum(bin(b).count('1') for b in data)
        bits = (len(data) + 1) * 8  # plus checksum byte
        tstates += ones * 2 * ONE_PULSE + (bits - ones) * 2 * ZERO_PULSE
    return tstates / 3500000


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--screen', type=Path,
                    help='SCREEN$ file (default: placeholder Horace screen)')
    ap.add_argument('--screen-addr', type=int,
                    default=placeholder_payload.SCREEN_ADDR)
    ap.add_argument('--game', type=Path,
                    help='game code file (default: placeholder Horace game)')
    ap.add_argument('--game-addr', type=int,
                    default=placeholder_payload.GAME_ADDR)
    ap.add_argument('--entry', type=int, default=placeholder_payload.ENTRY_ADDR,
                    help='game entry point the loader jumps to')
    ap.add_argument('--clear', type=int, default=24500,
                    help='BASIC CLEAR address (stack just below it)')
    ap.add_argument('--loader', type=Path,
                    help='reassembled turbo loader binary (default: built in)')
    ap.add_argument('-o', '--output', type=Path,
                    default=Path('zx-turbo-loader-demo.tzx'))
    args = ap.parse_args()

    screen = args.screen.read_bytes() if args.screen \
        else placeholder_payload.screen_bytes()
    game = args.game.read_bytes() if args.game \
        else placeholder_payload.game_bytes()
    loader = args.loader.read_bytes() if args.loader \
        else bytes.fromhex(LOADER_HEX)

    tape = build(screen, args.screen_addr, game, args.game_addr,
                 args.entry, loader, args.clear)
    args.output.write_bytes(tape)
    print(f'{args.output}: {len(tape)} bytes')
    print(f'  BASIC loader, then {len(loader)}-byte turbo loader at {LOADER_ADDR}')
    print(f'  SCREEN$ {len(screen)} bytes to {args.screen_addr}, '
          f'game {len(game)} bytes to {args.game_addr}, entry {args.entry}')
    print(f'  turbo blocks play for about '
          f'{load_time_seconds(screen, game):.0f} seconds '
          f'(standard speed would take about twice as long)')


if __name__ == '__main__':
    main()
