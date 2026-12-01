# One-time setup for a new project

Do this once per repo. It takes about 30 minutes, and every later screen then becomes a measure-fix-measure loop.

## 1. Fixture mode: render exactly the Figma frame

The comparison only works if the app draws the same content at the same size as the Figma frame.

1. **Env flag** (Expo: `EXPO_PUBLIC_FIGMA_FIXTURE=1`). When on:
   - The data layer returns the same strings/numbers as the mock in Figma: same words, dates, streaks and recent searches. Seed storage only when empty, so flows still work.
   - "Today" is pinned to whatever weekday the Figma mock shows.
   - Remote backends are off. Use mock repositories so screenshots are deterministic.
2. **Frame wrapper** (`assets/DesignFrame.tsx`): wrap the root navigator in a View of exactly the Figma frame size (e.g. 360×800) anchored top-left.
   - Provide a context that overrides screen size and safe-area insets with the Figma values (status bar 44, home indicator 34).
   - Let the frame width be overridden from a JSON file (`designFrameWidth.json`, `{ "width": 360 }`), so `design-check --width=390` can widen it through Fast Refresh without restarting Metro.
   - Every component must read size/insets from that context (a `useScreenSize` / `useSafeAreaInsets` shim) and never call `Dimensions` directly. Otherwise the 360pt frame leaks the real 390/393pt device width.
3. **Run Metro with the flag** on a fixed port (e.g. 8082) and keep that process alive across iterations. Restarting costs about a minute and loses the Fast Refresh loop.

## 2. design/screens.json

```json
{
  "fileKey": "<figma file key>",
  "device": { "width": 360, "height": 800, "scale": 3, "statusBar": 44, "homeIndicator": 34 },
  "defaultThreshold": 0.75,
  "devMask": [{ "x": 312, "y": 36, "w": 48, "h": 72, "note": "Expo Go dev menu button" }],
  "screens": [
    { "name": "home", "node": "0:490", "flow": "e2e/screens/home.yaml",
      "crop": { "height": 800 },
      "mask": [{ "x": 0, "y": 710, "w": 360, "h": 90, "note": "why masked" }] },
    { "name": "sheet-vocab", "node": "0:1330", "flow": "e2e/screens/sheet-vocab.yaml",
      "anchor": { "bottom": 34 } }
  ],
  "intendedDiffs": ["each deliberate deviation from Figma, with the reason"]
}
```

| Field | Meaning |
|---|---|
| `scale` | Simulator pixel ratio (3 for iPhone 16e / Pro). |
| `crop.height` | Figma frames taller than the device: the first-screen score compares only the first N pt. **Always pair it with `scroll`.** |
| `scroll` | `{"swipes": 8, "threshold"?: 0.75, "lengthTolerance"?: 2, "offsets"?: {...}, "mask"?: [...]}`: after the screen flow, swipe up N times, stitch, and score the full length as `<name>:전체`. Required for every frame taller than the device, because otherwise everything below the fold is never checked. |
| `anchor.bottom` | The Figma node is a component (bottom sheet), not a full frame. It is compared against the strip `bottom` pt above the frame bottom. |
| `mask` | Grey-out regions that can't match. Each needs `note` and `kind`: `"system"` (keyboard, OS UI, Expo Go dev button), or `"covered"` + `coveredBy: "<name>:전체"` when the masked UI (e.g. a tab bar Figma places at the frame end) is compared on another row. The mask gate fails anything else, because a masked app element is never compared at all. |
| `wide.ignore` | `["680-800"]` (pt ranges, Figma coords) + `note`: rows whose width behavior is intentional (a peeking carousel that fills evenly when it fits). |
| `gates` | `{ "assets": "<dir>", "fonts": { "appJson": "apps/x/app.json", "dir": "apps/x/assets/fonts" }, "texts": { "dir": "design/texts", "src": ["packages/core/src", "apps/x/src", "e2e", "supabase"] }, "audit": true }`. See SKILL.md §2. Put every place UI copy can come from into `texts.src`: screens, seed data, fixture data, and the Maestro flows that type input. |
| `texts` | Per screen: `{"ignore": [...], "map": {"<Figma text>": "<app text>"}, "note": "..."}`. Use `ignore` only for dynamic values (counts, dates, n/5, keyboard keys drawn in the frame) and strings the app composes (`'뜻 음'`). Use `map` for Figma copy mistakes you corrected, so the corrected string is still checked. |
| `offsets` | Per screen: `{"min"?: 2, "ignore": ["290-390"], "note": "..."}`. These are y-ranges in Figma pt that are intentionally off (they must match an `intendedDiffs` line). |
| `opaqueAssets` | `{ "<file>.png": "#F5F5F7" \| "fill" }`: the color each opaque PNG sits on (its corners must match ±4), or `fill` when it covers its container edge to edge. |
| `intendedDiffs` | The honest list of where you chose *not* to follow Figma (Figma copy-paste errors, platform rules). This is shown in the report. |

Find node ids with Figma MCP `get_metadata` on the page (frames are its top-level children). Use the frame for a screen and the component instance for sheets/dialogs.

## 3. Figma reference PNGs

- With `FIGMA_TOKEN`: design-check fetches `/v1/images/<fileKey>?ids=...&scale=1` itself.
- Without a token: export once via Figma MCP `get_screenshot` (or the Figma app) at 1x, and save to `design/figma/<name>.png`. Commit them, so the check runs offline and in CI.

## 3a. Figma text lists (text gate)

For each screen, save the `get_design_context` output for its node to a file (large results are already saved to a file by the tool), then run:

```
python3 scripts/extract-texts.py <saved output> design/texts/<name>.json <node>
```

It collects `<p>`/`<li>` text in order, joins `<br>` lines, and drops repeats. Commit `design/texts/`. Re-extract when the Figma copy changes. The first `text-check.py` run usually lists 10–40 strings: triage each one into "fix the copy", `ignore` (dynamic) or `map` (Figma mistake). In hankuk, four of them were real definition rewordings that every screenshot had passed.

## 3b. App assets (icons, illustrations)

- **Vector nodes → SVG.** `get_design_context` returns SVG asset URLs (`.../api/mcp/asset/<id>.svg`); download each and use it via `SvgXml`/an icon component. SVG has no matte, scales crisply, and makes colors tokenizable.
- **PNG only for photos and blend-mode layers** (multiply, soft-light, masks that react-native-svg doesn't render). Export **transparent**: Figma REST `GET /v1/images/<fileKey>?ids=<node>&format=png&scale=3` renders the node alone with transparency. `download_assets` and screenshots flatten onto the page background (#F5F5F7 etc.), so their edges carry that color as a fringe that is invisible on the same-colored fixture background and shows as a white line on dark/colored backgrounds.
- An opaque PNG is fine only when its baked background equals the color it sits on. Record that in `opaqueAssets`.
- `asset-check.py <dir> design/screens.json` runs as a gate. `defringe.py in.png out.png '#F5F5F7'` repairs a fringed PNG when re-exporting is impossible.

## 4. Capture flows (Maestro)

One flow per screen (`e2e/screens/<name>.yaml`). Each flow:
- runs a shared launch flow (`assets/launch.yaml` handles both native builds and Expo Go, including dismissing the Expo Go dev-menu intro),
- navigates by testID,
- ends with `waitForAnimationToEnd` and `takeScreenshot: design/actual/<name>`.

Add a `testID` on every screen root (`screen-home`) and on the buttons the flows tap.

## 5. design-check script

Copy `assets/design-check.mjs` to `scripts/` and add `"design:check": "node scripts/design-check.mjs"`. It:
1. refreshes Figma PNGs if `FIGMA_TOKEN` is set,
2. captures each screen via Maestro (`--no-capture` reuses the last captures; `--only=a,b` limits the screens),
3. crops the top-left `width×height` pt of the capture (×scale), downsizes to 1pt=1px and applies the masks,
4. runs `odiff --threshold=0.15 --antialiasing` and prints the match %,
5. runs `offset-check.py` on every scored row (≥2pt row shift fails),
6. for `scroll` screens, stitches the swipe captures (`scripts/stitch-scroll.py`) and scores the full length plus the length gate,
7. writes `design/report/<name>/{figma,impl,diff}.png` (and `<name>-full/`) plus `design/report/index.html`.

`--width=N` writes N into `designFrameWidth.json`, recaptures, and runs `scripts/anchor-check.py` per screen instead of odiff, then restores 360.

**Release fonts:** register custom fonts with the `expo-font` config plugin (`["expo-font", {"fonts": ["./assets/fonts/X.otf", ...]}]`) and reference them by PostScript name. Keep `useFonts` for Expo Go.

It expects `scripts/sim-target.sh` to pick a native build or Expo Go and print the Maestro `-e` args. Adapt that part to the project.

Gitignore `design/actual/` and `design/report/`; commit `design/figma/`, `design/screens.json` and `design/audit/`.

Copy `scripts/stitch-scroll.py`, `scripts/anchor-check.py`, `scripts/asset-check.py`, `scripts/offset-check.py`, `scripts/text-check.py` and `scripts/extract-texts.py` from the skill into the project's `scripts/`. design-check calls them by those paths.

## 6. Release-build fonts

`useFonts` (runtime registration) works in Expo Go and dev builds. In the hankuk TestFlight build, though, text still rendered in the system font. Embed fonts at build time:

```json
"plugins": [["expo-font", { "fonts": ["./assets/fonts/Pretendard-Regular.otf", "..."] }]]
```

Reference them by PostScript name (check with fontTools `name` id 6), and keep `useFonts` for Expo Go. Verify with `npx expo prebuild -p ios --no-install` in a scratch copy: `UIAppFonts` in Info.plist must list every file. The font gate checks the app.json side.
