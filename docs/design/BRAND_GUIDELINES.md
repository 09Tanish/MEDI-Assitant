# PreventVital brand guidelines (Phase 10)

## Logo

The official PreventVital **heart-and-DNA logo** was supplied on 2026-12-17 as one raster image
(1254 x 1254 px WebP, SHA-256 `14d99b9f…b86b6e0`): the symbol stacked above the "PreventVital" wordmark, on white.
The original file is kept unchanged at `frontend/public/brand/preventvital-logo-original.webp`.

### How the interface variants were made

`tools/derive_brand_assets.py` makes the interface files from the original. It does **not** redraw,
recolour, stretch or re-proportion anything:

1. It crops whole regions, splitting the image at the blank band it finds between the symbol (source rows
   187-927) and the wordmark (rows 944-1086).
2. It turns the white background transparent with an exact colour-to-alpha unmix. Composited on white, every pixel
   matches the original within 4/255 (the difference is only the removal of faint off-white background speckle).
3. It pads each piece and scales it **uniformly** to web sizes.

The crop rows, the round-trip error and the aspect ratios are recorded in `frontend/public/brand/derivation.json`.

| File | Contents | Used in |
|---|---|---|
| `preventvital-logo.png` (400 px tall) | Full stacked logo, as supplied | Sign-in card |
| `preventvital-symbol.png` (256 px square) | Heart-and-DNA mark only | Collapsed sidebar, mobile header, loading state |
| `preventvital-wordmark.png` (96 px tall) | "PreventVital" wordmark only | With the symbol in the sidebar and mobile drawer |
| `preventvital-favicon.png` (64 px) | Symbol | Favicon of the new pages (`static/brand/`) |

**Inline arrangement.** In the 30 px sidebar and drawer headers, the stacked logo's wordmark would be about 5 px
tall and illegible. There the interface places the supplied symbol and the supplied wordmark **side by side**.
Both pieces are unchanged; only their arrangement differs from the stacked original. **[SPEC]** If an official
horizontal lockup exists, supply it and it will replace this arrangement.

**Dark theme.** The artwork was designed on white. On navy, a transparent version loses its light highlights, and
the purple "Prevent" falls below a readable contrast. In the dark theme, every placement therefore shows the logo
on a small **white tile**, exactly as designed.

**Favicon.** The older Jinja pages (MediBot, labs and others) keep their existing favicon until the Phase 12
migration.

### Replacing or updating the logo

```bash
python tools/derive_brand_assets.py /path/to/supplied-logo.webp /tmp/pv-brand
cd frontend && node scripts/brand-assets.mjs /tmp/pv-brand && npm run build
```

`brand-assets.mjs` still accepts separate files (`<full> [<symbol>]`) and copies them byte for byte. Prefer vector
(SVG) masters when they exist.

**[SPEC]** Obtain from the logo owner: SVG masters, an official horizontal lockup, minimum size, clear space, and
approved backgrounds (especially dark). Then record them here.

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
