# PreventVital brand guidelines (Phase 10)

## Logo: not yet supplied

The Phase 10 request specifies the PreventVital **heart-and-DNA logo**, with its original design, proportions and
colours preserved. **No logo file was supplied with the request, and none exists in the repository.** The logo was
not redrawn, approximated or replaced with a generic heart icon. Until the files are supplied, the interface shows
a neutral placeholder:

* Full logo: the text wordmark "PreventVital", with "Prevent" in the brand gradient as text.
* Symbol (sidebar collapsed, mobile header, favicon): a "PV" monogram on the brand gradient.

### Installing the supplied logo

```bash
cd frontend
node scripts/brand-assets.mjs /path/to/preventvital-logo.svg /path/to/preventvital-symbol.svg
npm run build
```

The script copies the files **byte for byte**. It does no recolouring, cropping or re-proportioning. It updates
`src/brand/manifest.json`, so every placement uses them: full logo (sidebar, sign-in), symbol (collapsed sidebar,
mobile header, loading state) and favicon (also used by the Flask pages via `static/brand/`). Layout constrains the
logo by height only, so its aspect ratio is preserved. Prefer SVG. For PNG, supply a large image (at least 512 px
tall) with a transparent background.

**[SPEC]** Obtain from the logo owner: SVG masters, the symbol-only lockup, minimum size, clear space, and approved
backgrounds (light, dark). Then record them here.

## Colour

| Name | Hex | Role |
|---|---|---|
| Purple | `#7025B5` | Primary actions, links, focus ring (light theme) |
| Royal blue | `#075BD5` | Secondary accent, chart series 2, text accent |
| Magenta | `#EC289C` | Gradient stop only. As text use `#C0177F` (light) or `#F472B6` (dark) |
| Cyan | `#00BDE8` | Gradient stop and decoration only. **Never text on white** (2.2:1) |
| Navy | `#101828` | Text (light), background (dark) |
| Off-white | `#F8F9FC` | Page background (light), text (dark) |
| White | `#FFFFFF` | Cards (light) |
| Border | `#E2E8F0` | Dividers and card borders. Not used where a 3:1 boundary is needed (see `--border-strong`) |

**Brand gradient** (purple → blue → magenta → cyan). Use it selectively: the welcome card top rule, the logo
placeholder and the empty-state mark. Never use it behind body text, on buttons, or in clinical or emergency
states.

**Clinical state colours are not brand colours.** Emergency red (`#B42318`) and caution amber (`#FEF0C7` /
`#7A2E0E`) are reserved for safety meaning. They are never used decoratively, and brand colours never signal a
clinical state. No colour is ever used to label a result as good, bad, normal or abnormal.

## Voice

Plain, calm and factual. Say what is recorded and where it came from. Never "your results look great",
"don't worry" or "you're healthy". Assessments that are not available are called unavailable, with the reason.
