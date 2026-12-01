---
name: figma-parity
description: Make a React Native / Expo app match its Figma design pixel-for-pixel (1pt) and prove it with automated gates, not eyeballing. Sets up a fixture mode that renders the exact Figma frame, a per-screen Maestro capture + odiff scoring loop (design/screens.json + design-check) with full-length scroll comparison, wide-device alignment check, asset/font/mask gates and a per-node spec audit, then iterates screen by screen until every gate passes. Use this whenever the user wants an app to look like / match / follow / be identical to a Figma design, says "Figma 정합", "피그마랑 똑같이", "시안대로", "일치율", "디자인 QA", reports that a screen "looks different from Figma" on their phone or TestFlight, gives a figma.com URL for an existing RN/Expo screen, or starts building new screens from Figma in a project that already has design/screens.json — even if they don't mention screenshots or scores.
---

# Figma parity (React Native / Expo)

The goal is evidence, not a feeling. Each screen is diffed against its Figma frame, and a set of gates covers what a screenshot diff structurally cannot see. Developers who "eyeball" Figma usually land at 85–90%. The last 10% is line-height quirks, missing letterSpacing, shadows that shouldn't exist and 2–4pt drift, which only measurement finds.

The user who built this expects **100% intent**. "Close enough" or "the fonts differ anyway" is not acceptable. Anything you deliberately don't match goes into `intendedDiffs` with a reason, and everything else gets fixed.

## Why a high score is not enough (read this first)

In the project this skill came from, every screen scored 97–99%. Then the user and a tester opened the TestFlight build and found all of this within minutes:

| What the user saw | Why the score could not see it | Gate that now catches it |
|---|---|---|
| Home sections below the first screen were wrong | `crop.height: 800` cut 1690pt frames. 52% of the page was never compared | **Full length**: `scroll` → `<name>:전체` row |
| Radius 12 vs 10, text alpha 0.66, an icon that shouldn't exist | Each costs under 0.5%, and tuning to the score hides them | **Spec audit**: `design/audit/<name>.md` |
| Onboarding art and copy leaning left; grid cards leaving a right gap | Absolute Figma coords (`left: 30`) are perfect in a 360pt frame but drift on 390–440pt phones. Capture was only ever at 360 | **Wide**: `--width=390` → `anchor-check.py` |
| Fonts looked "off", rank numbers thin | Expo Go registers fonts at runtime via `useFonts`; the release IPA fell back to the system font | **Fonts**: `expo-font` plugin `fonts` must embed every font file |
| White line along the hat of a character illustration | The PNG was cut out on #F5F5F7, the same color as the fixture background, so the fringe was invisible in every capture | **Assets**: `asset-check.py` (matte fringe) |
| A beige box behind a statue image | An opaque PNG with a baked background, placed on a different color | **Assets**: `opaqueAssets` color check |
| Learn tab icon shape differed | The tab bar was masked on that screen "because Figma places it differently", so it was never compared anywhere | **Masks**: every mask must be `system` or `covered` by another compared row |
| Word screen ended 12pt longer; learn tab 7pt shorter | A 12pt blank strip at the bottom of an 878pt page still scores 97% | **Length**: `:전체` fails when app/Figma length differ by more than `scroll.lengthTolerance` (2pt) |
| 왠지 explanation missing one 도; ‘ ’ vs ' quotes; four dictionary definitions reworded | One glyph changes a few dozen pixels. Copy diffs never move the score | **Texts**: `text-check.py` — every Figma text string must exist verbatim in the source |
| Section titles 2pt high on every home section; learn title 2pt high | A 2pt shift of one text line costs ~0.1%, and it repeats on every screen using the component | **Offsets**: `offset-check.py` — per-row (dx, dy) over the whole image; ≥2pt fails |

The lesson isn't any single item. It's that **whatever the comparison does not cover, it silently passes.** Before you trust a number, ask "what is outside this crop, this width, this build type, this background?"

Never tell the user "all screens match" unless the full `design-check` (all gates) and `--width` run both passed. Say what was compared: ranges, widths, and build type.

## 0. Decide where you are

- **No `design/screens.json` in the repo** → do the one-time setup first: read `references/setup.md`. It covers the fixture frame, screens.json with gates, Figma PNGs, Maestro flows and the bundled scripts.
- **It exists** → `node scripts/design-check.mjs`. It prints the gates, then the scores. If the project's copy predates the gates (no `gates` key handling, no `scroll`, no `--width`), update it from `assets/design-check.mjs` and copy the `scripts/*.py` first.
- **Building a new screen from Figma** → add its entry (with `scroll` if taller than the device), flow and Figma PNG first, then implement against the score from the start.
- **The user reports something seen on a real device** → reproduce it with a gate first (`--width`, asset-check, release fonts), *then* fix. If no gate would have caught it, add one (section 6). Fixing only the instance leaves the class of bug open.

Skim `references/rn-ios-gotchas.md` before tuning. Most "why is this 3pt off" questions are answered there.

## 1. The loop (per screen, worst score first)

1. **Spec from Figma MCP, node by node.** Call `get_design_context` on the frame and on every sub-node whose numbers are unclear. Take sizes, paddings, gaps, radius, font size/weight/line-height, letterSpacing, colors *including alpha*, and shadows from the spec, not from the PNG. Note what's absent: no shadow, no border, an empty frame where you'd expect an icon.
   Also save the screen's text list once: save the `get_design_context` output to a file and run `extract-texts.py <file> design/texts/<name>.json <node>`. The text gate compares against it, so copy differences can't hide behind a 98% score.
2. **Write the audit table** `design/audit/<name>.md` while you read the spec:
   ```
   | Figma 노드 | 속성 | 시안 | 코드 | 판정 |
   | 0:495 오늘의 발견 카드 | radius | 10 | 10 | ✓ |
   | 0:823 보물 이미지 | 배경 | 투명 | 불투명 베이지 | ✗ |
   ```
   Every element gets a row: radius, color, size, line-height, shadow, text copy, icon path, image transparency. `✗` rows fail the gate until fixed or turned into `의도` with an `intendedDiffs` line. This step catches the sub-0.5% differences that the score never will.
3. **Translate layout intent, not coordinates.** Figma gives absolute `left/top` in a 360pt frame. Ask what each one means:
   - centered → centered container (`alignSelf: 'center'` + fixed width)
   - hugging the right edge → `right: 0`
   - spanning with padding → `left` + `right` (no fixed `width`)
   - a two-column grid → `flexBasis`/`flexGrow` (not `width: 156`)
   - a peeking carousel → keep the peek at narrow widths, fill evenly when everything fits

   `left: 98, width: 262` is only correct at exactly 360pt.
4. **Assets: vector stays vector.** Icons and flat illustrations go in as SVG (paths from `get_design_context`, `SvgXml`/icon components). Use PNG only for photos and for layers using blend modes (multiply / soft-light) that react-native-svg can't render. Then export them transparent; see `references/setup.md` §3b. Never ship a PNG cut out from a Figma screenshot or `download_assets` output, which is flattened onto the page background. Run `asset-check.py` and, if needed, `defringe.py`.
5. **Edit** to those numbers. New colors go into theme tokens. Copy numbers literally: gap 6 stays 6.
6. **Capture + score just that screen:** `node scripts/design-check.mjs --only=<name>` (20–40s with a live Metro). `--no-capture` re-scores the last capture, but don't use it right after a `--width` run, because the captures are then the wide ones.
7. **Look at it:**
   - `sbs.py design/report/<name>`: figma | impl | blend | diff. The ghosting in the blend shows *which* element is off.
   - `shift.py design/report/<name> x0 y0 x1 y1`: exact (dx, dy) of one element (dy>0 means the impl is lower). Fix the topmost offset first.
   - `crop.py`: zoom on icons, chips and dividers.
   - Long screens: the same tools work on `design/report/<name>-full`.
8. **Repeat** until the diff is only antialiasing or listed intent. Commit per screen with the score.

Score impact, in order: vertical rhythm high on the page → line heights → shadows/borders → weight/letterSpacing → icon shapes → colors. That order is for the *score*; the audit table is what catches the rest.

## 2. Gates (all must pass before "done")

`node scripts/design-check.mjs` runs these before capturing, and exits non-zero if any fail:

| Gate | Config | Fails when |
|---|---|---|
| Assets | `gates.assets` (dir) + `opaqueAssets` map | a PNG has a matte fringe (light edges + light transparent RGB); an opaque PNG isn't mapped, or its corner color ≠ the color it sits on (±4) |
| Fonts | `gates.fonts` (`appJson`, `dir`) | any font file in `dir` isn't in the `expo-font` plugin `fonts` list (not embedded in release builds) |
| Masks | every `mask` entry | a mask isn't `kind: "system"` (keyboard, OS UI) or `kind: "covered"` with `coveredBy` naming a row that really is compared (e.g. `home:전체`) |
| Audit | `gates.audit: true` | `design/audit/<name>.md` is missing or has `✗` rows |
| Texts | `gates.texts` (`dir`, `src`) + per-screen `texts.ignore` / `texts.map` | a Figma text string (from `design/texts/<name>.json`) isn't in the source verbatim (whitespace ignored) |
| Scores | `threshold` per screen | first-screen or `:전체` full-length score is below threshold |
| Offsets | per-screen `offsets` (`min`, `ignore` y-ranges); `scroll.offsets` for `:전체` | any content row is ≥2pt off in x or y (runs on every scored row) |
| Length | `scroll.lengthTolerance` (default 2) | stitched app length differs from the Figma frame height by more than that |

Then run separately: `node scripts/design-check.mjs --width=390`. It widens the fixture frame through `designFrameWidth.json` (Fast Refresh, no Metro restart), recaptures, and flags rows centered or right-attached in Figma that aren't at 390. Use a width ≤ the simulator's width (iPhone 16e = 390), because wider gets clipped. Intentional width behavior (a carousel that fills when it fits) goes in `wide.ignore` with a `note`.

Each gate has been validated against the original bug (the old onboarding layout, the old fringed PNG, the old statue). When you add a gate, prove it catches the original defect the same way, by temporarily reverting the fix. Otherwise you don't know it works.

## 3. Shared components

Fix shared elements (tab bar, chip, card, search field, icons) in the component, against the Figma *component* node, and re-run all screens afterwards. Icons: use the exact SVG path from `get_design_context`, and check the focused/filled variant separately. A filled variant often differs (no inner white line, different path), not just in fill color.

## 4. What not to "fix"

- **Read `intendedDiffs` before changing anything a gate flags.** A residual that looks like a bug may be a decision already made (e.g. "unify the gap at 32"). Undoing it silently reopens an argument the user already settled. If a gate flags an intended difference, record it in that gate's ignore with a `note` instead (`offsets.ignore`, `texts.map`).
- **Figma mistakes** (copy-paste text, duplicated divider): follow the correct behavior and add an `intendedDiffs` line. For text, use `texts.map` (Figma text → what the app shows) instead of `texts.ignore`. Ignoring hides any later regression of that string.
- **Platform rules** (a mini-app's mandated floating tab bar): implement the rule and list it.
- **Unmatchable in screenshots** (IME composition, caret, live keyboard, the Expo Go dev button): mask as `kind: "system"` with a `note`. A UI element *you* render is never `system`; if Figma places it differently on one frame, compare it on another row (`covered`).

## 5. Approval, baselines, report

The baseline (`design/baseline/`, `visual:approve`) is the user's sign-off: update it only after they approve.

```
Figma 정합 결과 (design-check · 360 전체 길이 + 390 정렬)
게이트: 에셋 OK · 폰트 OK(4) · 마스크 OK · 문구 OK(235) · 감사 OK
행 어긋남 OK(2pt+ 없음) · 전체 길이 3/3 일치
| 화면 | 이전 | 현재 | 전체 길이 |
| home | 90.6% | 98.1% | 97.6% (1690/1690pt) |
390pt 정렬: 17/17 OK
남은 차이: <screen>: <what and why>
의도된 차이: <intendedDiffs>
비교 안 된 것: <e.g. Android, 실기기 릴리스 빌드 미확인>
기준 이미지(design/baseline)는 확인 후 승인 필요
```

The "비교 안 된 것" line is mandatory. If the release build wasn't checked on a device, say so.

## 6. When something escapes anyway

A user or tester finding a difference means the gates have a hole. In the same turn:
1. Reproduce: which crop, width, build type or background hid it?
2. Fix the instance.
3. Add or extend a gate so the *class* is caught, prove it fires on the old code, and add a row to the table at the top of this file and to `references/setup.md`.

## Bundled files

- `assets/design-check.mjs`: capture, crop, mask, odiff, HTML report, `scroll` full length, `--width=N`, gates. Copy to `scripts/`.
- `scripts/stitch-scroll.py`: stitches scroll captures (auto-detects the fixed header/tab bar).
- `scripts/anchor-check.py`: wide-width alignment check (`--width`).
- `scripts/asset-check.py`: matte-fringe and opaque-background gate.
- `scripts/text-check.py`: text gate (Figma strings present verbatim in source). `scripts/extract-texts.py` builds `design/texts/<name>.json` from saved `get_design_context` output.
- `scripts/offset-check.py`: per-row (dx, dy) of every content band; design-check runs it on each scored row.
- `scripts/defringe.py`: removes a light matte fringe from a PNG (when re-exporting isn't possible).
- `scripts/sbs.py`, `scripts/shift.py`, `scripts/crop.py`: diff inspection.
- `assets/DesignFrame.tsx`: 360×800 Figma frame with width override (`designFrameWidth.json`).
- `assets/launch.yaml`: Maestro launch flow for native builds and Expo Go.
- `references/setup.md`: one-time setup, screens.json fields, asset export, release fonts.
- `references/rn-ios-gotchas.md`: iOS/RN rendering differences and capture pitfalls.
