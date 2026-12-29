# ZX Spectrum 48K Turbo Loader — Fast TZX Cassette Loader at 2× Speed

**A reusable turbo loader for the Sinclair ZX Spectrum 48K that loads
your SCREEN$ and game code from cassette at about twice standard
tape speed.** Drop in a loading screen and a machine-code game, run
one Python script, and get a ready-to-play TZX tape image for
emulators such as Fuse and for real 48K hardware through the EAR
socket.

![ZX Spectrum 48K Turbo Loader — 2x cassette speed](docs/social-card.png)

## Why a turbo loader?

A full 48K game at standard cassette speed takes around four
minutes to load. This loader halves that. Its pulse timings —
pilot 2042 T-states × 494, sync 875/613, zero bit 428+428, one bit
855+855 — run at roughly double the ROM loader's bit rate while
staying well inside what the Spectrum's EAR input and a decent tape
signal can follow. This turbo loader is an extracted
implementation of the Brian Bloodaxe turbo loader. Z80 assembly
source is included.

## Build a turbo tape for your game

You need Python 3 and nothing else — no packages, no assembler.

```bash
git clone https://github.com/tuklusan/zx-spectrum-48k-turbo-loader
cd zx-spectrum-48k-turbo-loader
python3 build_tape.py --screen my-screen.scr --game my-game.bin \
    --game-addr 32768 --entry 32768 -o my-game.tzx
```

That produces a four-part TZX tape image:

1. **BASIC initial loader** at standard speed — sets border and
   colours, `CLEAR`, loads the turbo loader, starts it.
2. **Turbo loader CODE block** at standard speed — 443 bytes of Z80
   machine code at 65024 (0xFE00), with its block table and entry
   jump patched for your game by the builder.
3. **SCREEN$ block** at turbo speed — your 6912-byte loading screen
   plus one XOR checksum byte, no flag byte.
4. **Game code block** at turbo speed — same format. The loader
   then restores the stack, enables interrupts and jumps straight
   to your entry point.

Options: `--screen-addr` (default 16384), `--clear` for the BASIC
CLEAR address (default 24500; keep the stack clear of your game),
`--loader` if you reassemble `src/turbo_loader.asm` with pasmo.

Running `python3 build_tape.py` with no arguments builds the demo
tape with the placeholder screen and game in
`placeholder_payload.py`, so you can see and hear the loader work
before using your own code. A ready-made demo is also on the
[Releases page](https://github.com/tuklusan/zx-spectrum-48k-turbo-loader/releases).

## Playing the tape

Load the `.tzx` in a ZX Spectrum emulator set to the 48K model —
Fuse, ZEsarUX, Spectaculator and others all handle TZX turbo
blocks — or play it into a real Spectrum's EAR socket from a tape
player or a TZXduino-style device. Border stripes show loading
progress, the SCREEN$ appears first, and a checksum failure prints
`LD ERR` instead of crashing into a half-loaded game.

The output is TZX rather than TAP for a simple reason: TAP cannot
store tape timings, so it cannot describe a turbo block at all.

## Limits and requirements

- **48K machine.** The loader calls ROM edge routines at
  0x05E3/0x05E7/0x05ED and runs from 65024–65466 (0xFE00–0xFFBA),
  so your screen and game blocks must not overwrite that area; a
  game ending at or before 65024 is fine.
- **One SCREEN$ block and one game block.** Join multi-part games
  into a single block first, zero-filling any gap.
- **Entry point** anywhere inside the game block; the loader jumps
  there with interrupts enabled and the BASIC stack restored.

## How it works

The loader is a plain CODE block. It reads a small table giving
each block's length and load address, loads the SCREEN$ and game
at turbo speed, checks each block, and jumps to the game entry
point. `src/turbo_loader.asm` is the full source.

## Adapt it with an AI agent

AI agentic adaptation of this turbo loader is encouraged, for ease
of use in games released using this loader. Point your AI coding
agent at this repository and your game, and ask it to build your
turbo tape, adjust the block layout, or adapt the loader source to
your release. The builder, the assembly source and this README are
written to be read and used by an agent as easily as by a person.

## Keywords

ZX Spectrum, Sinclair, 48K, turbo loader, fast loader, cassette,
tape loading, TZX, TAP, EAR socket, SCREEN$, Z80 assembly, machine
code, retro computing, 8-bit, Fuse emulator, real hardware,
loading screen, game loader, Brian Bloodaxe, AI agent,
SANYALnet Labs.

## Licence

MIT — see [LICENSE](LICENSE). Use the loader in your own ZX
Spectrum games, free or commercial; a credit is appreciated.
Rights in the placeholder demo game and screen remain with their
owners.
