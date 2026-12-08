#!/usr/bin/env python3
"""Glory in the Highest (Christmas Gospel) -- MIDI bed generator v2.

Implements the canonical structure spec received 2026-12-08:
  ~/workspace/goals/mureka-music-sales-weekly-test-and-7-track-album/files/
  glory-in-the-highest-structure-spec-2026-12-08.md

  * 78 BPM, 4/4, D major, 32 notated bars played as 36 bars
    (Intro 4 / Verse 8 / Pre-Chorus 4 / Chorus 8 /
     Bridge 4 x2 / Outro 4), two chords per bar, some bars
    splitting beats 3 and 4 into separate chords.
  * Performance guidelines from the spec:
      - 16th-note swing 54-58% on hats, ghost notes, piano comping
        (here: offbeat 16ths delayed by SWING_TICKS = 14 ticks,
        an implied swing ratio of (120+14)/240 = 55.8%)
      - snare accents on beats 2 and 4 at velocity 105-118
      - Verse dynamics 65-85, Chorus 100-120
      - piano LH octaves / 10ths, RH closed 3-4 note gospel
        voicings, grace-note slides (minor 3rd -> major 3rd)
        on dominant chords
      - CC1 / CC11 swells on organ and choir before section changes
      - intro = solo piano arpeggios, drum fill on the "and" of
        bar 4 beat 4, band enters at the Verse
      - outro ritardando via tempo events from notated bar 31,
        final bar fermata with a high-register piano arpeggio
        highlighting the 9th (E6)
  * No melody: structural bed under a Suno vocal.

Uses only the Python standard library -- no mido / pretty_midi --
same pattern as gospel-christmas-bed-midi-gen-2026-12-08.py (v1),
whose provisional guessed progression this build replaces.
Deterministic: seeded RNG, no timing jitter (swing is the only
timing offset), so a re-run is byte-identical.

Usage:
    python glory-in-the-highest-bed-midi-gen-v2-2026-12-08.py
    -> writes glory-in-the-highest-bed-2026-12-08.mid next to
       this script. Verification: run the companion script
       glory-in-the-highest-bed-midi-verify-v2-2026-12-08.py

Generated 2026-12-08; not canonical. The listening judgment is
the user's ear.
"""

import random
import struct
from pathlib import Path

# --- fixed parameters -------------------------------------------------
TEMPO_BPM = 78
PPQ = 480                      # ticks per quarter note
BAR = PPQ * 4                  # ticks per bar (1920)
S16 = PPQ // 4                 # ticks per 16th note (120)
SEED = 20261208                # fixed seed: same script -> identical MIDI
SWING_TICKS = 14               # delay on offbeat 16ths -> 55.8% swing
GRACE_TICKS = 40               # grace-note length / lead-in

PROGRAMS = {0: 0, 1: 17, 2: 33, 3: 53}   # piano, organ, bass, choir
CH_PIANO, CH_ORGAN, CH_BASS, CH_DRUMS, CH_CHOIR = 0, 1, 2, 9, 3

# --- chord vocabulary ---------------------------------------------------
# name -> (root pitch class, quality, bass pitch class)
# pitch classes: C=0 C#=1 D=2 E=4 F=5 F#=6 G=7 G#=8 A=9 Bb=10 B=11
CHORDS = {
    "D":       (2, "maj", 2),
    "Dmaj9":   (2, "maj9", 2),
    "D7":      (2, "7", 2),
    "D7/A":    (2, "7", 9),
    "D7/F#":   (2, "7", 6),
    "D/F#":    (2, "maj", 6),
    "D/A":     (2, "maj", 9),
    "G":       (7, "maj", 7),
    "Gmaj7":   (7, "maj7", 7),
    "Gmaj7/A": (7, "maj7", 9),
    "Gm6":     (7, "m6", 7),
    "Gm6/Bb":  (7, "m6", 10),
    "G#dim7":  (8, "dim7", 8),
    "Bm7":     (11, "m7", 11),
    "B7(#9)":  (11, "7#9", 11),
    "Em7":     (4, "m7", 4),
    "Em7/A":   (4, "m7", 9),
    "E7":      (4, "7", 4),
    "E7/G#":   (4, "7", 8),
    "A/C#":    (9, "maj", 1),
    "Am7":     (9, "m7", 9),
    "A7":      (9, "7", 9),
    "A7sus4":  (9, "7sus4", 9),
    "A13":     (9, "13", 9),
    "A13sus4": (9, "13sus4", 9),
    "F#m7":    (6, "m7", 6),
    "F#7":     (6, "7", 6),
    "F#7/A#":  (6, "7", 10),
}

# RH voicing shapes: ascending semitone offsets from the root.
# Rootless gospel voicings (the root lives in the LH / bass).
RH_INTERVALS = {
    "maj":    [4, 7, 12],
    "maj7":   [4, 7, 11, 14],
    "maj9":   [4, 7, 11, 14],
    "m7":     [3, 7, 10, 14],
    "m6":     [3, 7, 9],
    "7":      [4, 10, 14],
    "7sus4":  [5, 10, 14],
    "13":     [10, 14, 16, 21],
    "13sus4": [5, 10, 21],
    "7#9":    [10, 14, 15, 16],
    "dim7":   [3, 6, 9, 12],
}
# LH second note: the 10th (root + 12 + 3rd size); sus chords have
# no 3rd, so the octave stands in.
LH_THIRD = {"maj": 16, "maj7": 16, "maj9": 16, "7": 16, "13": 16,
            "7#9": 16, "m7": 15, "m6": 15, "dim7": 15,
            "7sus4": 12, "13sus4": 12}
SLIDE_QUALITIES = {"7", "13", "7#9"}   # dominants with a major 3rd

# --- structure: 36 played bars -------------------------------------------
# Each bar: list of (chord name, start beat, duration in beats).
# Notated bar numbers in comments; Bridge (notated 25-28) is played twice.
BRIDGE = [
    [("Gmaj7", 0, 2), ("F#7", 2, 2)],        # notated 25
    [("Bm7", 0, 2), ("E7", 2, 2)],           # notated 26
    [("Em7", 0, 2), ("D/F#", 2, 2)],         # notated 27
    [("Gmaj7", 0, 2), ("A7sus4", 2, 2)],     # notated 28
]
BARS = [
    # Intro (notated 1-4) -- solo piano
    [("Dmaj9", 0, 4)],                                   # 1
    [("Gmaj7/A", 0, 4)],                                 # 2
    [("Bm7", 0, 2), ("D7/A", 2, 2)],                     # 3
    [("Gmaj7", 0, 2), ("Em7/A", 2, 2)],                  # 4
    # Verse 1 (notated 5-12)
    [("D", 0, 2), ("A/C#", 2, 2)],                       # 5
    [("Bm7", 0, 2), ("Am7", 2, 1), ("D7", 3, 1)],        # 6
    [("Gmaj7", 0, 2), ("F#m7", 2, 1), ("Bm7", 3, 1)],    # 7
    [("Em7", 0, 2), ("A7sus4", 2, 1), ("A7", 3, 1)],     # 8
    [("D", 0, 2), ("F#7/A#", 2, 2)],                     # 9
    [("Bm7", 0, 2), ("E7/G#", 2, 2)],                    # 10
    [("Em7", 0, 2), ("D/F#", 2, 2)],                     # 11
    [("Gmaj7", 0, 2), ("A7sus4", 2, 2)],                 # 12
    # Pre-Chorus (notated 13-16) -- choir enters
    [("Bm7", 0, 2), ("E7", 2, 2)],                       # 13
    [("Gmaj7", 0, 2), ("F#m7", 2, 2)],                   # 14
    [("Em7", 0, 2), ("D/F#", 2, 1), ("G", 3, 1)],        # 15
    [("G#dim7", 0, 2), ("A7sus4", 2, 2)],                # 16 (break, 2nd half)
    # Chorus (notated 17-24) -- full gospel
    [("D", 0, 2), ("D7/F#", 2, 2)],                      # 17
    [("Gmaj7", 0, 2), ("G#dim7", 2, 2)],                 # 18
    [("D/A", 0, 2), ("B7(#9)", 2, 2)],                   # 19
    [("Em7", 0, 2), ("A13", 2, 2)],                      # 20
    [("D", 0, 2), ("F#7/A#", 2, 2)],                     # 21
    [("Bm7", 0, 2), ("Gm6/Bb", 2, 2)],                   # 22
    [("D/A", 0, 2), ("Bm7", 2, 1), ("Em7", 3, 1)],       # 23
    [("A7sus4", 0, 2), ("D", 2, 2)],                     # 24 (big hit, 1st half)
] + BRIDGE + BRIDGE + [
    # Outro (notated 29-32)
    [("D/F#", 0, 2), ("Gmaj7", 2, 2)],                   # 29
    [("Gm6", 0, 4)],                                     # 30
    [("D/A", 0, 2), ("A13sus4", 2, 2)],                  # 31 (rit. begins)
    [("Dmaj9", 0, 4)],                                   # 32 (fermata)
]
N_BARS = len(BARS)                                       # 36
BREAK_BAR = 15          # played index of notated 16 (dramatic break)
BIG_HIT_BAR = 23        # played index of notated 24
WALK_BAR = 10           # played index of notated 11 (E -> F# -> G walk)
FERMATA_BAR = 35        # played index of notated 32
RIT_START_BAR = 34      # played index of notated 31
SECTION_BOUNDARIES = [4, 12, 16, 24, 32]   # Verse/Pre/Chorus/Bridge/Outro


def section_of(bar: int) -> str:
    if bar < 4:
        return "Intro"
    if bar < 12:
        return "Verse"
    if bar < 16:
        return "Pre"
    if bar < 24:
        return "Chorus"
    if bar < 32:
        return "Bridge"
    return "Outro"


# piano RH stab patterns, as 16th indices within the bar
STAB_PATTERNS = {
    "Verse":  [0, 4, 7, 8, 12],
    "Pre":    [0, 4, 8, 12],
    "Chorus": [0, 3, 4, 6, 8, 11, 12, 14],
    "Bridge": [0, 4, 6, 8, 12, 14],
    "Outro":  [0, 8],
}
STAB_PATTERN_OVERRIDE = {BREAK_BAR: [0, 4, 8], BIG_HIT_BAR: [0, 8, 12],
                         RIT_START_BAR: [0, 8]}
STAB_DUR = {"Verse": 220, "Pre": 240, "Chorus": 170, "Bridge": 200,
            "Outro": 700}

# piano velocity bands per section: (stab lo, stab hi, LH velocity)
VEL = {
    "Verse":  (70, 82, 68),
    "Pre":    (84, 94, 76),
    "Chorus": (104, 116, 102),
    "Bridge": (102, 112, 98),
    "Outro":  (72, 84, 66),
}


def vlq(value: int) -> bytes:
    """Encode an integer as a MIDI variable-length quantity."""
    buf = [value & 0x7F]
    value >>= 7
    while value:
        buf.append(0x80 | (value & 0x7F))
        value >>= 7
    return bytes(reversed(buf))


def track_chunk(event_bytes: bytes) -> bytes:
    body = event_bytes + b"\x00\xff\x2f\x00"
    return b"MTrk" + struct.pack(">I", len(body)) + body


def render_events(events):
    """events: (tick, order, seq, raw). Order: -2 program, -1 CC,
    0 note-off, 1 note-on -- offs land before ons at the same tick."""
    out = bytearray()
    pos = 0
    for tick, _order, _seq, raw in sorted(events,
                                          key=lambda e: (e[0], e[1], e[2])):
        delta = max(0, tick - pos)
        out += vlq(delta) + raw
        pos += delta
    return bytes(out)


def pitch_at_or_above(pc: int, low: int) -> int:
    p = low
    while p % 12 != pc:
        p += 1
    return p


def voice(root_pc: int, intervals, anchor: int):
    """Closed ascending voicing: each interval placed at the lowest
    pitch >= anchor (first) / above the previous note (rest)."""
    pitches = []
    prev = anchor - 1
    for iv in intervals:
        p = pitch_at_or_above((root_pc + iv) % 12, prev + 1)
        pitches.append(p)
        prev = p
    return pitches


def build_midi() -> bytes:
    rng = random.Random(SEED)
    seq = [0]

    def emit(ev, tick, order, raw):
        seq[0] += 1
        ev.append((max(0, tick), order, seq[0], raw))

    def note_on(ev, tick, channel, pitch, vel):
        emit(ev, tick, 1, bytes([0x90 | channel, pitch, vel]))

    def note_off(ev, tick, channel, pitch):
        emit(ev, tick, 0, bytes([0x80 | channel, pitch, 0x40]))

    def note(ev, tick, channel, pitch, vel, dur):
        note_on(ev, tick, channel, pitch, vel)
        note_off(ev, tick + dur, channel, pitch)

    def cc(ev, tick, channel, controller, value):
        emit(ev, tick, -1, bytes([0xB0 | channel, controller, value]))

    def swung(tick, index16):
        return tick + (SWING_TICKS if index16 % 2 == 1 else 0)

    piano, organ, bass, drums, choir = [], [], [], [], []
    for ch, prog in PROGRAMS.items():
        target = {0: piano, 1: organ, 2: bass, 3: choir}[ch]
        emit(target, 0, -2, bytes([0xC0 | ch, prog]))
    cc(organ, 0, CH_ORGAN, 11, 70)
    cc(choir, 0, CH_CHOIR, 11, 70)

    # CC1/CC11 swells leading into each section change
    for b in SECTION_BOUNDARIES:
        t = b * BAR
        for ch, ev in ((CH_ORGAN, organ), (CH_CHOIR, choir)):
            for dt, val in ((-480, 45), (-300, 65), (-180, 85), (-60, 112)):
                cc(ev, t + dt, ch, 11, val)
        cc(organ, t - 480, CH_ORGAN, 1, 12)
        cc(organ, t - 60, CH_ORGAN, 1, 100 if b == 16 else 40)

    for bar_idx, segments in enumerate(BARS):
        section = section_of(bar_idx)
        bar_start = bar_idx * BAR
        seg_info = []   # (name, root, quality, bass_pc, start_tick, dur_ticks, rh)
        for name, start_beat, dur_beats in segments:
            root, quality, bass_pc = CHORDS[name]
            rh = voice(root, RH_INTERVALS[quality], 60)
            seg_info.append((name, root, quality, bass_pc,
                             bar_start + int(start_beat * PPQ),
                             int(dur_beats * PPQ), rh))

        def seg_at(index16):
            beat = index16 / 4
            for info in seg_info:
                start_b = (info[4] - bar_start) / PPQ
                if start_b <= beat < start_b + info[5] / PPQ:
                    return info
            return seg_info[-1]

        is_break_seg = lambda info: (bar_idx == BREAK_BAR
                                     and info[4] == bar_start + 2 * PPQ)

        # ---------- piano ----------
        if section == "Intro":
            # solo arpeggios: LH bass/root/10th sustained + RH 8th-note cycle
            for name, root, quality, bass_pc, s_tick, s_dur, rh in seg_info:
                lh = [pitch_at_or_above(bass_pc, 36),
                      pitch_at_or_above(root, 36),
                      pitch_at_or_above(root, 36) + LH_THIRD[quality]]
                for p in sorted(set(lh)):
                    note(piano, s_tick, CH_PIANO, p, 46, s_dur - 20)
                cycle = [0, 1, 2, 3, 2, 3, 1, 2]
                steps = s_dur // (PPQ // 2)
                for i in range(steps):
                    p = rh[cycle[i % len(cycle)] % len(rh)]
                    note(piano, s_tick + i * (PPQ // 2), CH_PIANO, p,
                         50 + (i % 4) * 3, 200)
        elif bar_idx == FERMATA_BAR:
            name, root, quality, bass_pc, s_tick, s_dur, rh = seg_info[0]
            lh = [pitch_at_or_above(root, 36),
                  pitch_at_or_above(root, 36) + LH_THIRD[quality]]
            for p in lh:
                note(piano, s_tick, CH_PIANO, p, 62, s_dur - 20)
            for p in rh:   # soft bell-like chord stab on beat 1
                note(piano, s_tick, CH_PIANO, p, 68, 700)
            high = [p + 12 for p in rh]          # F#5 A5 C#6 E6
            for i, p in enumerate(high):         # arpeggio, beats 1-2
                note(piano, s_tick + i * (PPQ // 2), CH_PIANO, p,
                     60 + i * 4, 220)
            # the 9th (E6) held to the end of the bar -- the fermata
            note(piano, s_tick + 2 * PPQ, CH_PIANO, high[-1], 70,
                 2 * PPQ)
        else:
            lo, hi, lh_vel = VEL[section]
            pattern = STAB_PATTERN_OVERRIDE.get(bar_idx,
                                                STAB_PATTERNS[section])
            stab_dur = STAB_DUR[section]
            graced = set()
            for idx in pattern:
                info = seg_at(idx)
                name, root, quality, bass_pc, s_tick, s_dur, rh = info
                tick = swung(bar_start + idx * S16, idx)
                if section == "Chorus" and idx in (4, 12):
                    vel = rng.randint(110, 118)      # beats 2 & 4 accents
                else:
                    vel = rng.randint(lo, hi)
                dur = stab_dur
                if bar_idx == BIG_HIT_BAR and idx == 0:
                    dur = 900                        # the big hit, beats 1-2
                if is_break_seg(info) and idx == 8:
                    dur = 300                        # dramatic break hit
                if quality in SLIDE_QUALITIES and id(info) not in graced:
                    graced.add(id(info))
                    third = [p for p, iv in zip(rh, RH_INTERVALS[quality])
                             if iv % 12 == 4][0]
                    gvel = max(lo, min(127, vel - 6))
                    note(piano, tick - GRACE_TICKS, CH_PIANO, third - 1,
                         gvel, GRACE_TICKS)
                for p in rh:
                    note(piano, tick, CH_PIANO, p, vel, dur)
            # LH: bass note (slash) + root + 10th, sustained per segment
            for name, root, quality, bass_pc, s_tick, s_dur, rh in seg_info:
                lh = [pitch_at_or_above(bass_pc, 36),
                      pitch_at_or_above(root, 36),
                      pitch_at_or_above(root, 36) + LH_THIRD[quality]]
                dur = 300 if is_break_seg(
                    (name, root, quality, bass_pc, s_tick, s_dur, rh)) \
                    else s_dur - 30
                for p in sorted(set(lh)):
                    note(piano, s_tick, CH_PIANO, p, lh_vel, dur)

        # ---------- organ (sustained per segment; silent in Intro/fermata)
        if section != "Intro" and bar_idx != FERMATA_BAR:
            o_vel = {"Verse": 62, "Pre": 68, "Chorus": 76,
                     "Bridge": 72, "Outro": 60}[section]
            for name, root, quality, bass_pc, s_tick, s_dur, rh in seg_info:
                o_rh = voice(root, RH_INTERVALS[quality][:3], 56)
                dur = 300 if is_break_seg(
                    (name, root, quality, bass_pc, s_tick, s_dur, rh)) \
                    else s_dur
                for p in o_rh:
                    note(organ, s_tick, CH_ORGAN, p, o_vel, dur)

        # ---------- choir (enters at the Pre-Chorus)
        if section in ("Pre", "Chorus", "Bridge") or (
                section == "Outro" and bar_idx != FERMATA_BAR):
            c_vel = {"Pre": 64, "Chorus": 78, "Bridge": 74,
                     "Outro": 58}[section]
            for name, root, quality, bass_pc, s_tick, s_dur, rh in seg_info:
                c_rh = voice(root, RH_INTERVALS[quality][:3], 63)
                dur = 300 if is_break_seg(
                    (name, root, quality, bass_pc, s_tick, s_dur, rh)) \
                    else s_dur
                for p in c_rh:
                    note(choir, s_tick, CH_CHOIR, p, c_vel, dur)

        # ---------- bass ----------
        if section != "Intro":
            for name, root, quality, bass_pc, s_tick, s_dur, rh in seg_info:
                bp = pitch_at_or_above(bass_pc, 33)
                info = (name, root, quality, bass_pc, s_tick, s_dur, rh)
                if is_break_seg(info):
                    note(bass, s_tick, CH_BASS, bp, 82, 300)
                elif bar_idx == WALK_BAR and s_tick == bar_start + 2 * PPQ:
                    # E -> F# -> G ascending walk-up into the next bar
                    note(bass, s_tick, CH_BASS, bp, 76, PPQ - 40)
                    note(bass, s_tick + PPQ, CH_BASS,
                         pitch_at_or_above(7, 33), 76, PPQ - 40)
                elif section in ("Chorus", "Bridge"):
                    beats = s_dur // PPQ
                    for b_i in range(beats):
                        p = bp if b_i % 2 == 0 else bp + 7
                        note(bass, s_tick + b_i * PPQ, CH_BASS, p,
                             86 if b_i % 2 == 0 else 82, PPQ - 80)
                else:
                    vel = {"Verse": 74, "Pre": 80, "Outro": 66}[section]
                    note(bass, s_tick, CH_BASS, bp, vel, s_dur - 40)

        # ---------- drums ----------
        def drum(idx, pitch, vel, dur=120, raw_tick=None):
            tick = raw_tick if raw_tick is not None else swung(
                bar_start + idx * S16, idx)
            note(drums, tick, CH_DRUMS, pitch, vel, dur)

        if bar_idx == 3:
            # fill on the "and" of beat 4: triplet pickup, toms rising
            base = bar_start + 14 * S16
            for i, (off, pitch, vel) in enumerate(
                    ((0, 45, 70), (80, 47, 82), (160, 50, 95))):
                note(drums, base + off, CH_DRUMS, pitch, vel, 110)
        elif section == "Verse" or section == "Pre":
            if bar_idx == 4:
                drum(0, 49, 88, 240)                 # crash: band entrance
            drum(0, 36, 92)
            drum(8, 36, 92)
            drum(4, 38, rng.randint(105, 112))
            if not (bar_idx == BREAK_BAR):
                drum(12, 38, rng.randint(105, 112))
            for i in range(0, 16, 2):
                if bar_idx == BREAK_BAR and i >= 8:
                    break                            # the break: silence
                drum(i, 42, 54)
        elif section in ("Chorus", "Bridge"):
            if bar_idx == 16:
                drum(0, 49, 100, 240)                # crash: chorus entrance
            if bar_idx == 24:
                drum(0, 49, 92, 240)                 # crash: bridge entrance
            kicks = (0, 6, 8, 14) if section == "Chorus" else (0, 8, 14)
            for i in kicks:
                drum(i, 36, 96)
            drum(4, 38, rng.randint(108, 116))
            drum(12, 38, rng.randint(108, 116))
            for i in (3, 11):                        # ghost notes (swung)
                drum(i, 38, rng.randint(34, 44))
            hat_idx = range(16) if section == "Chorus" else range(0, 16, 2)
            for i in hat_idx:
                drum(i, 42, 62 if i % 2 == 0 else 46)
        elif section == "Outro":
            if bar_idx in (32, 33):
                drum(0, 36, 84)
                drum(4, 38, 96)
                drum(12, 38, 96)
                for i in range(0, 16, 2):
                    drum(i, 42, 46)
            elif bar_idx == RIT_START_BAR:
                drum(0, 36, 80)
                drum(4, 38, 92)

    # ---------- conductor: tempo map with outro ritardando ----------
    tempo_events = [(0, TEMPO_BPM)]
    rit_bpms = [76, 73, 70, 67, 63, 59, 55, 51]
    for i, bpm in enumerate(rit_bpms):
        tempo_events.append((RIT_START_BAR * BAR + i * PPQ, bpm))
    conductor = bytearray()
    pos = 0
    for tick, bpm in tempo_events:
        us = round(60_000_000 / bpm)
        conductor += vlq(tick - pos) + b"\xff\x51\x03" + us.to_bytes(3, "big")
        pos = tick
        if tick == 0:
            conductor += vlq(0) + b"\xff\x58\x04\x04\x02\x18\x08"   # 4/4

    header = b"MThd" + struct.pack(">IHHH", 6, 1, 6, PPQ)
    return header + track_chunk(bytes(conductor)) \
        + track_chunk(render_events(piano)) \
        + track_chunk(render_events(organ)) \
        + track_chunk(render_events(bass)) \
        + track_chunk(render_events(drums)) \
        + track_chunk(render_events(choir))


def main() -> None:
    out_path = Path(__file__).with_name("glory-in-the-highest-bed-2026-12-08.mid")
    data = build_midi()
    out_path.write_bytes(data)
    print(f"wrote {out_path.name} ({len(data)} bytes)")
    print(f"tempo={TEMPO_BPM} BPM bars={N_BARS} (36 played / 32 notated) "
          f"ticks={N_BARS * BAR} seed={SEED} swing={SWING_TICKS} ticks")


if __name__ == "__main__":
    main()
