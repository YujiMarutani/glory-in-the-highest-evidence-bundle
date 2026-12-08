#!/usr/bin/env python3
"""Independent verification for glory-in-the-highest-bed-2026-12-08.mid.

Re-parses the written Standard MIDI File with a minimal reader written
separately from the generator (no shared code path; the chord and
segment tables below are typed independently from the spec
glory-in-the-highest-structure-spec-2026-12-08.md), and checks:

  * header format 1, 6 tracks, 480 PPQ; time signature 4/4
  * tempo map: 78 BPM at tick 0; ritardando only from notated bar 31
    (played bar 34), strictly decreasing, ending at <= 55 BPM
  * programs piano 0 / organ 17 / bass 33 / choir 53; drums on ch 9
  * 36 played bars (69120 ticks)
  * every segment's first bass note matches the spec's slash-chord
    bass (or chord root); required chord tones present per segment
    in the piano (notes of >= 120 ticks starting inside the segment)
  * intro bars 1-4 piano only (drum fill allowed at the end of bar 4)
  * swing: offbeat-16th hats / piano comping delayed by 10-19 ticks
    (implied ratio within 54-58%); ghost snares swung in the
    Chorus / Bridge
  * velocities: Verse piano within 65-85, Chorus piano within
    100-120, snare backbeat 105-118 on beats 2 and 4 (the notated
    bar 16 break excepted), intro piano quiet (<= 68)
  * CC11 swells (with CC1) on organ and choir before each section
    change; grace-note slides present on dominants
  * fermata bar: E6 (the 9th) held >= 900 ticks
  * determinism: regenerating yields byte-identical output

Usage: python glory-in-the-highest-bed-midi-verify-v2-2026-12-08.py
Exit code 0 = all checks pass. Generated 2026-12-08; not canonical.
"""

import hashlib
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
MID = HERE / "glory-in-the-highest-bed-2026-12-08.mid"
GEN = HERE / "glory-in-the-highest-bed-midi-gen-v2-2026-12-08.py"

PPQ = 480
BAR = PPQ * 4
S16 = PPQ // 4
N_BARS = 36
TOTAL_TICKS = N_BARS * BAR          # 69120
RIT_TICK = 34 * BAR                 # ritardando starts at played bar 34

# chord name -> (bass pitch class, required pitch classes present)
# pitch classes: C=0 C#=1 D=2 E=4 F=5 F#=6 G=7 G#=8 A=9 Bb=10 B=11
CH = {
    "D":       (2, {2, 6, 9}),
    "Dmaj9":   (2, {2, 6, 1, 4}),
    "D7":      (2, {2, 6, 0}),
    "D7/A":    (9, {2, 6, 0}),
    "D7/F#":   (6, {2, 6, 0}),
    "D/F#":    (6, {2, 6, 9}),
    "D/A":     (9, {2, 6, 9}),
    "G":       (7, {7, 11, 2}),
    "Gmaj7":   (7, {7, 11, 6}),
    "Gmaj7/A": (9, {7, 11, 6}),
    "Gm6":     (7, {7, 10, 4}),
    "Gm6/Bb":  (10, {7, 10, 4}),
    "G#dim7":  (8, {8, 11, 2, 5}),
    "Bm7":     (11, {11, 2, 9}),
    "B7(#9)":  (11, {11, 3, 9, 2}),
    "Em7":     (4, {4, 7, 2}),
    "Em7/A":   (9, {4, 7, 2}),
    "E7":      (4, {4, 8, 2}),
    "E7/G#":   (8, {4, 8, 2}),
    "A/C#":    (1, {9, 1, 4}),
    "Am7":     (9, {9, 0, 7}),
    "A7":      (9, {9, 1, 7}),
    "A7sus4":  (9, {9, 2, 7}),
    "A13":     (9, {9, 1, 7, 6}),
    "A13sus4": (9, {9, 2, 7, 6}),
    "F#m7":    (6, {6, 9, 4}),
    "F#7":     (6, {6, 10, 4}),
    "F#7/A#":  (10, {6, 10, 4}),
}

# played bar -> [(chord name, start beat), ...]  (Bridge played twice)
SEGMENTS = [
    [("Dmaj9", 0)],
    [("Gmaj7/A", 0)],
    [("Bm7", 0), ("D7/A", 2)],
    [("Gmaj7", 0), ("Em7/A", 2)],
    [("D", 0), ("A/C#", 2)],
    [("Bm7", 0), ("Am7", 2), ("D7", 3)],
    [("Gmaj7", 0), ("F#m7", 2), ("Bm7", 3)],
    [("Em7", 0), ("A7sus4", 2), ("A7", 3)],
    [("D", 0), ("F#7/A#", 2)],
    [("Bm7", 0), ("E7/G#", 2)],
    [("Em7", 0), ("D/F#", 2)],
    [("Gmaj7", 0), ("A7sus4", 2)],
    [("Bm7", 0), ("E7", 2)],
    [("Gmaj7", 0), ("F#m7", 2)],
    [("Em7", 0), ("D/F#", 2), ("G", 3)],
    [("G#dim7", 0), ("A7sus4", 2)],
    [("D", 0), ("D7/F#", 2)],
    [("Gmaj7", 0), ("G#dim7", 2)],
    [("D/A", 0), ("B7(#9)", 2)],
    [("Em7", 0), ("A13", 2)],
    [("D", 0), ("F#7/A#", 2)],
    [("Bm7", 0), ("Gm6/Bb", 2)],
    [("D/A", 0), ("Bm7", 2), ("Em7", 3)],
    [("A7sus4", 0), ("D", 2)],
    [("Gmaj7", 0), ("F#7", 2)],
    [("Bm7", 0), ("E7", 2)],
    [("Em7", 0), ("D/F#", 2)],
    [("Gmaj7", 0), ("A7sus4", 2)],
    [("Gmaj7", 0), ("F#7", 2)],
    [("Bm7", 0), ("E7", 2)],
    [("Em7", 0), ("D/F#", 2)],
    [("Gmaj7", 0), ("A7sus4", 2)],
    [("D/F#", 0), ("Gmaj7", 2)],
    [("Gm6", 0)],
    [("D/A", 0), ("A13sus4", 2)],
    [("Dmaj9", 0)],
]
SEG_END = {}   # (bar, seg idx) -> end tick


def read_vlq(data: bytes, pos: int):
    value = 0
    while True:
        byte = data[pos]
        pos += 1
        value = (value << 7) | (byte & 0x7F)
        if not byte & 0x80:
            return value, pos


def parse_track(data: bytes):
    """Return dict with tempo events, time sig, programs, CC events,
    and notes as (onset, channel, pitch, velocity, duration)."""
    assert data[:4] == b"MTrk", "not an MTrk chunk"
    length = struct.unpack(">I", data[4:8])[0]
    body = data[8:8 + length]
    pos, tick = 0, 0
    tempos, time_sig, programs, ccs, notes = [], None, {}, [], []
    open_notes = {}
    status = None
    while pos < len(body):
        delta, pos = read_vlq(body, pos)
        tick += delta
        byte = body[pos]
        if byte == 0xFF:
            mtype = body[pos + 1]
            mlen, pos2 = read_vlq(body, pos + 2)
            payload = body[pos2:pos2 + mlen]
            if mtype == 0x51 and mlen == 3:
                tempos.append((tick, round(60_000_000
                                            / int.from_bytes(payload, "big"))))
            if mtype == 0x58 and mlen == 4:
                time_sig = (payload[0], payload[1])
            if mtype == 0x2F:
                break
            pos = pos2 + mlen
        elif byte in (0xF0, 0xF7):
            mlen, pos2 = read_vlq(body, pos + 1)
            pos = pos2 + mlen
        else:
            if byte & 0x80:
                status = byte
                pos += 1
            kind = status & 0xF0
            channel = status & 0x0F
            if kind == 0xC0:
                programs[channel] = body[pos]
                pos += 1
            elif kind == 0xB0:
                ccs.append((tick, channel, body[pos], body[pos + 1]))
                pos += 2
            elif kind in (0x90, 0x80):
                pitch, vel = body[pos], body[pos + 1]
                pos += 2
                if kind == 0x90 and vel:
                    open_notes.setdefault((channel, pitch), []).append(
                        (tick, vel))
                else:
                    stack = open_notes.get((channel, pitch), [])
                    if stack:
                        on_tick, on_vel = stack.pop(0)
                        notes.append((on_tick, channel, pitch, on_vel,
                                      tick - on_tick))
            else:   # other channel messages: 2 data bytes (1 for 0xD0)
                pos += 1 if kind == 0xD0 else 2
    return {"tempos": tempos, "time_sig": time_sig, "programs": programs,
            "ccs": ccs, "notes": notes}


def main() -> int:
    failures = []

    def check(name, ok, detail=""):
        print(("PASS " if ok else "FAIL ") + name
              + (f" -- {detail}" if detail else ""))
        if not ok:
            failures.append(name)

    data = MID.read_bytes()
    check("file exists and is a MIDI header", data[:4] == b"MThd",
          f"{len(data)} bytes")
    fmt, ntracks, ppq = struct.unpack(">HHH", data[8:14])
    check("format 1, 6 tracks, 480 PPQ", (fmt, ntracks, ppq) == (1, 6, 480),
          f"format={fmt} tracks={ntracks} ppq={ppq}")

    pos, raw_tracks = 14, []
    while pos < len(data):
        length = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        raw_tracks.append(data[pos:pos + 8 + length])
        pos += 8 + length
    check("6 track chunks found", len(raw_tracks) == 6)

    conductor = parse_track(raw_tracks[0])
    check("time signature is 4/4", conductor["time_sig"] == (4, 2),
          f"sig={conductor['time_sig']}")
    tempos = conductor["tempos"]
    check("tempo at tick 0 is 78 BPM",
          bool(tempos) and tempos[0] == (0, 78), f"tempos[:1]={tempos[:1]}")
    rit = [b for t, b in tempos if t > 0]
    check("ritardando: changes only from played bar 34, strictly "
          "decreasing, ending <= 55 BPM",
          all(t >= RIT_TICK for t, _ in tempos if t > 0)
          and len(rit) >= 4
          and all(a > b for a, b in zip(rit, rit[1:]))
          and rit[-1] <= 55,
          f"rit={rit}")

    tracks = [parse_track(t) for t in raw_tracks[1:]]
    # order: piano, organ, bass, drums, choir
    programs = {}
    for t in tracks:
        programs.update(t["programs"])
    check("programs piano 0 / organ 17 / bass 33 / choir 53",
          programs == {0: 0, 1: 17, 2: 33, 3: 53}, str(programs))

    piano = tracks[0]["notes"]
    organ = tracks[1]["notes"]
    bass = tracks[2]["notes"]
    drums = tracks[3]["notes"]
    choir = tracks[4]["notes"]
    check("drums all on channel 9",
          bool(drums) and all(c == 9 for _, c, *_ in drums))

    all_ticks = [t + d for tr in tracks for t, _, _, _, d in tr["notes"]]
    all_ticks += [t for tr in tracks for t, *_ in tr["ccs"]]
    check("total length is 36 bars (69120 ticks)",
          max(all_ticks) == TOTAL_TICKS, f"last tick={max(all_ticks)}")

    def in_bar(notes, b):
        return [n for n in notes if n[0] // BAR == b]

    # --- bass: silence in the intro, slash/root per segment after ---
    check("bass silent in intro (bars 1-4)", not any(
        t // BAR < 4 for t, *_ in bass))
    bass_bad = []
    for b in range(4, N_BARS):
        segs = SEGMENTS[b]
        for i, (name, start_beat) in enumerate(segs):
            s_tick = b * BAR + int(start_beat * PPQ)
            end_beat = segs[i + 1][1] if i + 1 < len(segs) else 4
            e_tick = b * BAR + int(end_beat * PPQ)
            cand = sorted(n for n in bass if s_tick <= n[0] < e_tick)
            want_pc = CH[name][0]
            if not cand or cand[0][0] > s_tick + 30 \
                    or cand[0][2] % 12 != want_pc:
                bass_bad.append((b + 1, name))
    check("bass note matches slash/root at every segment (bars 5-36)",
          not bass_bad, f"bad={bass_bad[:5]}")

    # --- piano chord tones per segment ---
    tone_bad = []
    for b in range(N_BARS):
        segs = SEGMENTS[b]
        for i, (name, start_beat) in enumerate(segs):
            s_tick = b * BAR + int(start_beat * PPQ)
            end_beat = segs[i + 1][1] if i + 1 < len(segs) else 4
            e_tick = b * BAR + int(end_beat * PPQ)
            got = {p % 12 for t, _, p, _, d in piano
                   if s_tick <= t < e_tick and d >= 120}
            if not CH[name][1] <= got:
                tone_bad.append((b + 1, name, sorted(CH[name][1] - got)))
    check("required chord tones present per segment (piano)",
          not tone_bad, f"bad={tone_bad[:5]}")
    check("piano plays in all 36 bars",
          all(in_bar(piano, b) for b in range(N_BARS)))

    # --- intro isolation ---
    others = organ + bass + choir
    check("intro bars 1-3: piano only",
          not any(t // BAR < 3 for t, *_ in others + drums))
    fill_ok = all(t >= 3 * BAR + 14 * S16 for t, *_ in
                  [n for n in drums if n[0] // BAR == 3]) \
        and any(n[0] // BAR == 3 for n in drums)
    check("intro bar 4: drums only as the fill at the 'and' of beat 4",
          fill_ok and not any(t // BAR == 3 for t, *_ in others))

    # --- section presence ---
    check("organ silent in intro and fermata bar, present bars 5-35",
          not any(t // BAR < 4 or t // BAR == 35 for t, *_ in organ)
          and all(in_bar(organ, b) for b in range(4, 35)))
    check("choir silent before Pre-Chorus and in fermata bar, "
          "present bars 13-35",
          not any(t // BAR < 12 or t // BAR == 35 for t, *_ in choir)
          and all(in_bar(choir, b) for b in range(12, 35)))
    check("drums silent in bars 1-3 and fermata bar, present bars 5-35",
          not any(t // BAR < 3 or t // BAR == 35 for t, *_ in drums)
          and all(in_bar(drums, b) for b in range(4, 35)))

    # --- snare backbeat ---
    snare = [(t, v) for t, _, p, v, _ in drums if p == 38]
    missing = []
    for b in range(4, 32):
        beats = (PPQ,) if b == 15 else (PPQ, 3 * PPQ)  # bar 16 = the break
        for beat in beats:
            if not any(t == b * BAR + beat and 105 <= v <= 118
                       for t, v in snare):
                missing.append((b + 1, beat // PPQ + 1))
    check("snare on beats 2 and 4 at velocity 105-118 (bars 5-32, "
          "break bar 16 beat 4 excepted)", not missing,
          f"missing={missing[:5]}")
    stray = [(t, v) for t, v in snare if v >= 100 and t // BAR >= 4
             and t % BAR not in (PPQ, 3 * PPQ)]
    check("no loud snare outside beats 2 and 4", not stray,
          f"stray={stray[:3]}")

    # --- swing ---
    def swing_delay(tick):
        """Delay if the onset sits on a swung offbeat 16th, else None."""
        pos = tick % BAR
        idx, rem = divmod(pos, S16)
        if idx % 2 == 1 and 10 <= rem <= 19:
            return rem
        return None

    hats = [t for t, _, p, _, _ in drums if p == 42]
    hat_bad = [t for t in hats
               if not (t % S16 == 0 or swing_delay(t) is not None)]
    delays = [swing_delay(t) for t in hats if swing_delay(t) is not None]
    ratio = (S16 + (sum(delays) / len(delays))) / (2 * S16) * 100 \
        if delays else 0
    check("hi-hats: on-grid or swung 10-19 ticks, >= 20 swung, "
          "implied swing ratio within 54-58%",
          not hat_bad and len(delays) >= 20 and 54 <= ratio <= 58,
          f"bad={len(hat_bad)} swung={len(delays)} ratio={ratio:.1f}%")
    piano_swung = [t for t, _, _, _, d in piano
                   if d >= 120 and swing_delay(t) is not None]
    check("piano comping: >= 8 swung offbeat-16th stabs",
          len(piano_swung) >= 8, f"n={len(piano_swung)}")
    ghosts = [(t, v) for t, v in snare if 25 <= v <= 55
              and 16 <= t // BAR < 32 and swing_delay(t) is not None]
    check("ghost snares swung in Chorus/Bridge (>= 8)",
          len(ghosts) >= 8, f"n={len(ghosts)}")

    # --- velocity bands ---
    verse_vel = [v for t, _, _, v, _ in piano if 4 <= t // BAR < 12]
    check("Verse piano velocities within 65-85",
          bool(verse_vel) and all(65 <= v <= 85 for v in verse_vel),
          f"range={min(verse_vel)}-{max(verse_vel)}")
    chorus_vel = [v for t, _, _, v, _ in piano if 16 <= t // BAR < 24]
    check("Chorus piano velocities within 100-120",
          bool(chorus_vel) and all(100 <= v <= 120 for v in chorus_vel),
          f"range={min(chorus_vel)}-{max(chorus_vel)}")
    intro_vel = [v for t, _, _, v, _ in piano if t // BAR < 4]
    check("Intro piano quiet (velocity <= 68)",
          bool(intro_vel) and max(intro_vel) <= 68,
          f"max={max(intro_vel)}")

    # --- CC swells before section changes ---
    all_ccs = [(t, c, n, v) for tr in tracks for t, c, n, v in tr["ccs"]]
    swell_bad = []
    for b in (4, 12, 16, 24, 32):
        t0 = b * BAR
        for ch in (1, 3):
            ev = sorted((t, v) for t, c, n, v in all_ccs
                        if c == ch and n == 11 and t0 - 480 <= t < t0)
            vals = [v for _, v in ev]
            if len(vals) < 3 or any(a >= b for a, b in zip(vals, vals[1:])) \
                    or vals[0] > 60 or vals[-1] < 100:
                swell_bad.append((b + 1, ch))
    check("CC11 swells on organ and choir before each section change",
          not swell_bad, f"bad={swell_bad}")
    cc1_bad = [b + 1 for b in (4, 12, 16, 24, 32)
               if not any(c == 1 and n == 1 and b * BAR - 480 <= t < b * BAR
                          for t, c, n, _ in all_ccs)]
    check("CC1 present in each section-change window (organ)",
          not cc1_bad, f"bad={cc1_bad}")

    # --- grace-note slides ---
    onsets = sorted((t, p) for t, _, p, _, _ in piano)
    onset_set = set(onsets)
    graces = [(t, p) for t, _, p, _, d in piano if d <= 60
              and any((t + dt, p + 1) in onset_set for dt in (35, 40, 45))]
    check("grace-note slides (minor 3rd -> major 3rd) on dominants "
          "(>= 6)", len(graces) >= 6, f"n={len(graces)}")

    # --- fermata ---
    e6 = [d for t, _, p, _, d in piano if t // BAR == 35 and p == 88]
    check("fermata bar: E6 (the 9th) held >= 900 ticks",
          bool(e6) and max(e6) >= 900, f"durs={e6}")

    # --- determinism ---
    before = hashlib.sha256(data).hexdigest()
    subprocess.run([sys.executable, str(GEN)], check=True, capture_output=True)
    after = hashlib.sha256(MID.read_bytes()).hexdigest()
    check("deterministic: identical bytes on re-run", before == after,
          f"sha256 {before[:12]}...")

    print(f"\n{len(failures)} failure(s)." if failures
          else "\nAll checks passed.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
