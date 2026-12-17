# Third-party notices: PreventVital frontend (Phase 10)

This file lists the third-party code, fonts and design references used by `frontend/` and by the bundle built
from it into `static/app/`. Each licence below was checked against the package metadata in `node_modules`
(`package.json` `license` field) or against the upstream repository on 2026-12-17. **[LEGAL]** A legal reviewer
should confirm these notices before a public release.

## Source code adapted into this repository

| Component | Licence | Where | How it is used |
|---|---|---|---|
| shadcn/ui (new-york-v4 registry) | MIT, Copyright (c) 2023 shadcn | `src/components/ui/*.tsx` | 26 components copied from `apps/v4/registry/new-york-v4/ui/` at github.com/shadcn-ui/ui (16 in Phase 10; accordion, checkbox, popover, progress, radio-group, select, table, tabs, toggle and toggle-group added in Phase 12). Changes: import paths, React 19 ref handling, one dark-mode colour removed from `button.tsx`, and inactive tab text set to `muted-foreground` in `tabs.tsx` for WCAG contrast, and a focusable scroll container in `table.tsx` for keyboard scrolling. Each file has a header naming its origin. |

MIT licence text (shadcn/ui):

```
MIT License

Copyright (c) 2023 shadcn

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
documentation files (the "Software"), to deal in the Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of
the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

## Runtime dependencies bundled into `static/app/`

| Package | Version | Licence |
|---|---|---|
| react, react-dom | 19.x | MIT |
| radix-ui (Radix Primitives) | 1.9.0 | MIT |
| @tanstack/react-query | 5.x | MIT |
| recharts | 3.x | MIT |
| lucide-react | 1.x | ISC |
| class-variance-authority | 0.7.1 | Apache-2.0 |
| clsx | 2.1.1 | MIT |
| tailwind-merge | 3.x | MIT |
| get-nonce | 1.0.1 | MIT |
| @fontsource-variable/inter (Inter typeface) | 5.3.2 | SIL Open Font License 1.1 |

Exact versions are pinned in `package-lock.json`. The Inter font files are served from `static/app/assets/`.
Their licence is shipped next to them as `static/app/licenses/Inter-OFL-1.1.txt`, copied from
`public/licenses/`. Build-only tools (Vite, TypeScript, Tailwind CSS, Vitest, Testing Library) are not shipped.

## Design references (no code or assets copied)

| Reference | Use | Licence status |
|---|---|---|
| shadcn/ui documentation, https://ui.shadcn.com/docs | Primary implementation reference | The component source is MIT (above); re-checked on 2026-12-17 against `LICENSE.md` in github.com/shadcn-ui/ui. The documentation site was blocked during the build and was opened afterwards for this check; the component source was read from the MIT repository on GitHub. |
| AstryX components, https://astryx.atmeta.com/components | Pattern reference only, as the Phase 10 request specifies | **MIT** (Copyright (c) 2026 Meta Platforms, Inc.). Checked on 2026-12-17: the site links to github.com/meta/astryx, whose `LICENSE` file is the MIT licence; the site itself links Meta's open-source terms of use (opensource.fb.com/legal/terms). No AstryX code, styles, icons or assets are included, so no AstryX notice is required. Only general interaction patterns (layout, citation cards, composer) informed the design. If AstryX code is copied later, keep its MIT notice. |

## Brand assets

The PreventVital heart-and-DNA logo (`public/brand/`) is the project's own artwork, supplied by the project owner
on 2026-12-17. It is not third-party material and is not covered by the licences above. The interface variants are
crops of the supplied file with the background made transparent, scaled uniformly; nothing was redrawn. See
`docs/design/BRAND_GUIDELINES.md`.

## Medical illustrations (Phase 12)

Illustrations are third-party works with their own licences, recorded per file in
`frontend/src/illustrations/registry.json` and `docs/design/MEDICAL_ILLUSTRATION_REGISTRY.md`. They are shown with
their attribution wherever they appear.
