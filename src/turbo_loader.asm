; ZX Spectrum 48K turbo loader.
; (C) 2026 SANYALnet Labs. MIT licence: see LICENSE.
;
; Loaded by BASIC as a CODE block at 0xFE00. Turbo-loads two blocks
; (SCREEN$, then game) and jumps to the game entry point.
;
; Tape timings written by build_tape.py:
;   pilot pulse 2042 T-states x 494, sync 875/613,
;   zero bit 428+428, one bit 855+855.
; About twice cassette speed. Each turbo block is the stored bytes
; plus one XOR checksum byte, with no separate flag byte. On a
; checksum error the loader prints LD ERR and stops; rewind and
; start again.
;
; Assemble with:  pasmo turbo_loader.asm turbo_loader.bin
; The result is 443 bytes for 0xFE00-0xFFBA. build_tape.py contains
; the same bytes and patches the block table and entry jump, so the
; table values below are only the placeholder demo defaults.
; Keep the table and the entry jump at their fixed offsets.
; The game and screen must not overwrite 0xFE00-0xFFFF.

        org     0xfe00

; --- support code, 0xFE00 ---
start:  ld      (saved_sp),sp   ; BASIC stack, restored before entry jump
        jp      core

; Read one bit (two pulse edges) through the ROM edge routine.
; Carry clear on entry means load, as in the ROM loader.
read_bit:
        and     a
        call    0x05ed
        ret     nc
        and     a
        jp      0x05ed

; A block loaded and checksummed. HL = its table entry, B = blocks left
; including this one, both pushed by the core.
next_block:
        pop     hl
        pop     bc
        dec     b
        jr      z,done
        push    bc
        push    hl
        dec     b
        nop
        nop
        nop
        pop     hl
        pop     bc
        jp      core_loop

done:   nop
        nop
        nop
        nop
        nop
        nop
        ld      sp,(saved_sp)
        ld      iy,0x5c3a       ; ERR_NR, as BASIC expects
        im      1
        ei
entry_jump:
        jp      24576           ; game entry, patched by build_tape.py

        ds      0xfe62-$,0

saved_sp:
        dw      0

        ds      0xfe83-$,0

; --- block table, read backwards from 0xFE8F, 6 bytes per block ---
; length, load address, unused word. First block loaded is last here.
game_entry:
        dw      40475           ; game length, patched by build_tape.py
        dw      24501           ; game address, patched by build_tape.py
        dw      0
screen_entry:
        dw      6912            ; SCREEN$ length, patched by build_tape.py
        dw      16384           ; SCREEN$ address, patched by build_tape.py
        dw      0

        ds      0xff00-$,0

; --- turbo core, 0xFF00 ---
core:   ld      sp,0xffff
        ld      hl,0xfe8f       ; end of block table
        ld      b,2             ; blocks to load
core_loop:
        push    bc
        ld      de,0xfffa       ; -6: previous table entry
        add     hl,de
        push    hl
        ld      e,(hl)          ; DE = block length
        inc     hl
        ld      d,(hl)
        inc     hl
        ld      c,(hl)          ; BC = load address
        inc     hl
        ld      b,(hl)
        push    bc
        pop     ix              ; IX = load address
        di
        ld      a,0x0f
        out     (0xfe),a        ; white border
        in      a,(0xfe)
        rra
        and     0x20
        or      0x06
        ld      c,a             ; C = EAR level + border colour, ROM style
        cp      a
pilot_wait:
        jp      nz,load_error
pilot_call:
        call    0x05e7          ; ROM LD-EDGE-2: wait for pilot
        jr      nc,pilot_wait
        ld      l,0x18
delay:  djnz    delay
        dec     l
        jr      nz,delay
        call    0x05e3          ; ROM LD-EDGE-1
        jr      nc,pilot_wait
        ld      h,0xc4
        ld      l,0x00
pilot:  ld      b,0x9c
        call    0x05e3
        jr      nc,pilot_wait
        ld      a,0xc6
        cp      b
        jr      nc,pilot_call   ; pilot pulse too long/short: keep waiting
        inc     h
        jr      nz,pilot
sync1:  ld      b,0xc9
        call    0x05e7
        jr      nc,pilot_wait
        ld      a,b
        cp      0xd4
        jr      nc,sync1
        call    0x05e7
        jr      nc,load_error   ; second sync edge failed
        ld      a,c
        xor     0x03            ; swap border stripe colours
        ld      c,a
        ld      h,0x00          ; H = running XOR checksum
        ld      b,0xb0
        jr      first_bit
store:  ld      (ix+0),l
        inc     ix
        dec     de
        ld      b,0xb2
first_bit:
        ld      l,0x01          ; sentinel bit
bit_loop:
        call    read_bit
        jr      nc,load_error
        ld      a,0xc2          ; pulse count threshold: 0 bit or 1 bit
        cp      b
        rl      l
        ld      b,0xb0
        jp      nc,bit_loop
        ld      a,h
        xor     l               ; checksum ^= byte
        ld      h,a
        ld      a,d
        or      e
        jr      nz,store
        ld      a,h
        or      a               ; checksum byte must bring H to zero
        jr      nz,load_error
        jp      next_block
        jp      nz,core_loop
        im      1
        ei
        jp      0xf625

load_error:
        ld      hl,error_text
        call    print_text
error_halt:
        jr      error_halt      ; stop here

print_text:
        push    bc
        push    de
        push    hl
        ld      b,0x04
        call    0x0e44          ; ROM: open channel
        pop     hl
print_loop:
        ld      a,(hl)
        or      a
        jr      z,print_done
        rst     0x10            ; ROM: print character
        inc     hl
        jr      print_loop
print_done:
        pop     de
        pop     bc
        ret

error_text:
        db      "LD ERR",0

        end     start
