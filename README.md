# Evidence Bundle — "Glory in the Highest" (Christmas Gospel MIDI Bed v2)

This bundle is a third-party reproducibility pack for one specific claim: **the MIDI bed for "Glory in the Highest" was generated from a structure specification that was locked in advance, and the generated file was then checked by a separate verification script; re-running the generator from this bundle produces a byte-identical MIDI file.** Everything needed to test that claim — the specification, the generator, the verifier, and the reference output — is included here, so any third party can re-run the generation and the checks in their own environment and compare hashes. Nothing in this bundle asserts anything about musical quality; the checks test conformance to the specification only.

## Contents

| File | Role | SHA-256 |
|---|---|---|
| `glory-in-the-highest-structure-spec-2026-12-08.md` | The canonical structure specification (32 notated bars / 36 played bars, 78 BPM, D major, chord progression per section, MIDI performance guidelines) from which the bed was generated. | `b28c3e6ae7ee90f1fbdd44acf703a1b7a44281bcce1a3243d122d264b42b80a4` |
| `glory-in-the-highest-bed-midi-gen-v2-2026-12-08.py` | The generator. Python 3, standard library only, fixed seed (20261208). Writes the `.mid` file next to itself. | `a6238c418fd8cd4a0c090d06a84a6411259b52f99c2b92441f37158291c79359` |
| `glory-in-the-highest-bed-midi-verify-v2-2026-12-08.py` | The verification script. An independent MIDI parser (does not import the generator) that runs 31 checks against the `.mid` file located next to itself. | `65f5df4fb130f89e5af473ccd3a459a9437fb26a4c8c5f5e6d250a2d345de61e` |
| `glory-in-the-highest-bed-2026-12-08.mid` | The reference output: Standard MIDI File (format 1, 6 tracks, 480 PPQ, 36 played bars). | `f9de5fa5ac448657c9913ce8f7d06cc3a958f8d122b7ad76beed591d850d36d4` |

## Reproduction steps

Requires Python 3 (standard library only — no packages to install). Both scripts operate on the `.mid` file located in the same directory as the script, so work in a copy of this bundle if you want to keep the reference file untouched.

1. **Regenerate.** Run the generator:

   ```
   python3 glory-in-the-highest-bed-midi-gen-v2-2026-12-08.py
   ```

   This (re)writes `glory-in-the-highest-bed-2026-12-08.mid` next to the script.

2. **Compare hashes.** Compute the SHA-256 of the produced file:

   ```
   sha256sum glory-in-the-highest-bed-2026-12-08.mid
   ```

   It must equal the reference hash listed above:

   ```
   f9de5fa5ac448657c9913ce8f7d06cc3a958f8d122b7ad76beed591d850d36d4
   ```

3. **Verify.** Run the verifier against the `.mid` (the bundled reference copy, or your regenerated one):

   ```
   python3 glory-in-the-highest-bed-midi-verify-v2-2026-12-08.py
   ```

   The expected result is **31/31 checks passed**. The checks cover, among other things: file format and track layout, the tempo map including the outro ritardando, every chord segment's bass note against the specification, the 16th-note swing ratio, per-section velocity ranges, and controller (CC1/CC11) swells. Note that the 31st check is a determinism check: the verifier re-runs the generator (which it expects to find in the same directory) and confirms the regenerated file is byte-identical — so keep the generator alongside when running the verifier, exactly as laid out in this bundle.

## Provenance

- The structure specification was authored by **Yuji Marutani** and locked section by section (Intro / Verse / Pre-Chorus / Chorus / Bridge-Vamp / Outro) through the **X-THREAD-SECTION-LOCK-001** process on **2026-12-08**: each section was sent, confirmed as "locked" by the counterpart, and only then assembled.
- The generator and the verifier were written by the **Muse execution seat** (the assistant's file/execution role in the author's multi-AI workflow), and the original generation and verification runs were also performed by that same seat.
- That last point is stated plainly: the verifier is a separate program with its own parser, but generation and verification were **not** performed by independent parties. This bundle exists precisely so that the checks do not have to be taken on trust — anyone can re-run them. The bundle is designed to support independent third-party reproduction and verification.
- The structure specification was authored by Yuji Marutani; the archival note “generator unconfirmed” refers only to the unverified originating seat of the pasted source document, not to the authorship of the specification.

## Date

Assembled 2026-12-08.
