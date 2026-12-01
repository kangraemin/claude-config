# React Native (iOS) rendering gotchas for pixel matching

These came out of matching a whole app (hankuk) to Figma at 98–99%. Each one cost real time to find. Check this list before you start nudging margins by trial and error.

## Text

- **Figma line-height ≠ RN lineHeight placement.** Figma centers the glyphs in the line box. RN on iOS adds the extra leading *above* the text. A text with a large lineHeight draws lower than Figma. Prefer to:
  - copy Figma's `font-size` and `line-height` exactly via a helper (e.g. `font(size, weight, lhRatio)` → `{fontSize, lineHeight: size*lh}`), then
  - fix the remaining 1–3pt with `shift.py` on that single text node, not by guessing.
- **lineHeight 1 (100%) draws text 1–3pt high** (≈1pt at 14–18pt, 2pt at 20pt, 3pt at 24pt). Glyphs get clipped or ride up. Add a marginTop of that size and take the same amount off a fixed sibling (gap/padding), so nothing below moves. `offset-check.py` finds every such line. In hankuk they were the section titles, the learn title and the underlined word links.
- **TextInput with lineHeight pushes the text down** (it's vertically off-center). Omit lineHeight on inputs (`lineHeight: undefined` after spreading the font helper). Let the input's height plus padding center the text.
- **Hangul wrapping:** Figma breaks Korean per character. `lineBreakStrategyIOS="none"` matches it; `'hangul-word'` wraps one line early. Verify at the *same width as the Figma frame*. Comparing a 390pt device to a 360pt frame once gave the opposite (wrong) conclusion.
- **letterSpacing:** Figma gives `-2%` / `-0.02em`. RN wants absolute pt (`size * -0.02`). Missing it widens long titles by several pt.
- **Font weight mapping:** match Figma's weight name to the font family actually bundled. A system-font fallback looks close but measures differently. Check whether the custom font really loaded before you tune spacing.
- **Fixture ≠ release build for fonts.** Expo Go shows Pretendard via `useFonts`. The release IPA may not (hankuk TestFlight drew Apple SD Gothic Neo, heavier and wider). Embed via the `expo-font` plugin. To tell them apart from a user screenshot, compare glyph widths of one title line against the simulator capture: the system font is clearly wider.
- **Input composition (IME) state** (e.g. `결ㅈ` vs `결지`) and the caret can't be matched in a screenshot. Mask them or accept them as residual.

## Layout

- **Images need explicit width/height.** `resizeMode="contain"` with only one dimension gives different sizes per device. Copy the Figma image node's x/y/w/h, even if that means `position:'absolute'` inside a fixed-height container.
- **An `Image` with `absoluteFill` inside an absolute View may not render.** Give it explicit width/height.
- **RN `Modal` renders outside the fixture frame** (full device size). Draw sheets/dialogs as absolute Views inside the screen so they land in the 360×800 frame. Keep sheet buttons outside the ScrollView, pinned to the bottom like Figma.
- **mixBlendMode / opacity effects** must go on a wrapper `View`, not the `Image`, or iOS ignores them.
- **Shadows:** Figma `drop-shadow(0 2 5 rgba(209,209,223,.41))` maps to `shadowColor:'#D1D1DF', shadowOpacity:.41, shadowRadius:2.5, shadowOffset:{0,2}` (the RN radius is about half the Figma blur). Many Figma cards have *no* shadow. Give the shared Card a `flat` prop instead of piling overrides on top.
- **Dividers:** Figma often draws a 1px separate rectangle between rows. Put it as its own View between items (not a borderBottom on each row), so the first/last rows match.
- **Safe-area-dependent padding:** use `insets.bottom + N` from Figma for scroll content bottom padding. Hardcoding a value that looked right on one device drifts on others.
- **Tab bar:** Figma bars often have no top border and use padding (e.g. paddingTop 9) instead of centering. Copy the numbers from the component node, not from the screen frame.

- **Absolute Figma coordinates break on wider phones.** The fixture is 360pt; real iPhones are 375–440pt. `left: 30` art and `width: 156` grid cells were 98% in the fixture and visibly skewed on a 402pt phone. Anchor by intent (center / right / flex) and run `--width=390`.

## Capture / tooling

- **"The text looks smaller than the Figma mirror on my phone" isn't a size bug.** The Figma mobile app and its mirror scale the 360pt frame to fill the device width (×1.09 on a 393pt phone). The app renders 1pt = 1pt, as Figma's own 360 frame intends. Compare against the 360 fixture capture, not the mirror. If the user wants larger text on wide phones, that's a new design decision, not a parity fix.
- **Score blind spots, by size:** 1–2pt row shifts (≈0.1%), one-glyph copy changes (≈0.05%) and a 12pt longer page (≈1%) all stay above any sane threshold. They have their own gates (offsets, texts, length). Don't lower the threshold to catch them.

- **Matching backgrounds hide asset defects.** A fringe matted on #F5F5F7, on a #F5F5F7 fixture background, diffs as 0. Assets are checked by `asset-check.py`, not by screenshots.
- **Masks are blind spots.** A tab bar masked "because Figma places it at the frame end" hid a wrong icon for the whole project. Only mask system UI, or prove the masked part is compared elsewhere (`covered`).

- **Expo Go draws a floating dev-menu button** (top-right gear) on every screen. Mask it globally (`devMask`) only for Expo Go captures, not for native builds.
- **System keyboard** is never in Figma (or it's a mock). Mask its area.
- **Maestro `back` doesn't exist on iOS.** Navigate by tapping in-app back buttons (give them testIDs).
- **Maestro 2.x `takeScreenshot: design/actual/x`** writes under the `--test-output-dir`, not the CWD. Collect it from `<out>/**/takeScreenshot/design/actual/*.png`.
- **Animations:** add `waitForAnimationToEnd` before the screenshot, and avoid `Animated` loops in fixture mode. A blinking element makes scores flap ±1%.
- **Hook environments may put a PIL-less `/usr/bin/python3` first on PATH.** Pick a python that can import PIL (the bundled design-check does this).
