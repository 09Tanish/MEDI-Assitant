# Frontend architecture (Phase 10)

> **PreventVital only.** Written for Phase 10; all pages are React since Phase 12. MediBot at `/` is a [separate application](../medibot/README.md); neither page links the other.
> Unknown addresses get `templates/not_found.html`.

Phase 10 introduces the React interface and migrates **VITA, Overview and Settings** to it. All other pages
(`/labs`, `/health-profile`, `/vital-score`, `/risks`, `/programs`, `/knowledge`, `/review`, `/validation`, the
anonymous MediBot at `/`) stay as Flask templates and keep working unchanged. They are reachable from the new
navigation. The full migration is Phase 12.

## Stack

| Concern | Choice |
|---|---|
| UI | React 19, TypeScript (strict), Vite |
| Styling | Tailwind CSS v4 with CSS-variable design tokens (`frontend/src/styles/tokens.css`) |
| Components | shadcn/ui new-york-v4 source copied into `frontend/src/components/ui/` (MIT), built on Radix Primitives |
| Icons | lucide-react |
| Server state | TanStack Query |
| Charts | Recharts (values only: no target bands or ranges) |
| Font | Inter (self-hosted from @fontsource-variable, OFL) |

Licences: `frontend/THIRD_PARTY_NOTICES.md`.

## Serving model: same origin, no Node in production

* `npm run build` writes the bundle to `static/app/`, with a manifest at `static/app/.vite/manifest.json`. **The built
  bundle is committed**, so the Flask server needs no Node toolchain. CI rebuilds it and fails if the committed
  files differ from the build (`frontend` job in `.github/workflows/tests.yml`). The build is deterministic: two
  consecutive builds give identical hashes.
* Flask serves `/vita`, `/overview` and `/settings` from `templates/spa.html`. The template reads the manifest and
  links the hashed JS and CSS. If no build exists, it shows a plain fallback that still lists 112 and
  Tele-MANAS 14416.
* The API is the existing `/api/v1/*`, on the same origin, with the same session cookie and the same CSRF
  double-submit header (`frontend/src/lib/api.ts` reads the CSRF cookie and sends `X-CSRF-Token`).
  Authentication, consent and authorisation stay on the server. The interface only reflects them.

## Content Security Policy

SPA pages get the unchanged site CSP, with one addition: `style-src 'self' 'nonce-<per-response nonce>'`.
Radix's scroll lock (react-remove-scroll) injects a `<style>` element. The nonce is passed to it through
`get-nonce` (`main.tsx` reads `data-style-nonce` from `#root`). `script-src` stays `'self'` only. There is no
`unsafe-inline` and no `unsafe-eval`. Non-SPA pages keep the exact previous CSP. Tests:

* `tests/vita/test_pages.py::test_spa_pages_are_served_with_the_unchanged_csp` (fresh nonce on each response)
* `test_built_assets_contain_no_inline_style_or_eval`
* The browser demo records zero CSP violations.

## Source layout

```
frontend/
  src/main.tsx              bootstraps theme, nonce, QueryClient, router by data-page
  src/App.tsx               /auth/me gate; lazy-loads VitaPage, OverviewPage, SettingsPage; SignInPage
  src/components/ui/        shadcn/ui components (16)
  src/components/shell/     AppShell (sidebar, header, breadcrumbs, mobile drawer, bottom nav), nav.ts
  src/components/vita/      EmergencyPanel, AssistantMessage, Citations, Composer, ConversationList,
                            ContextPanel, HistoryChart, ResponseBlocks
  src/brand/                Logo component + manifest (logo files are installed, never redrawn)
  src/lib/                  api client, types, theme, utils
  src/styles/               tokens.css, index.css
  scripts/contrast.mjs      WCAG contrast check of every token pair (fails the build on a failure)
  scripts/brand-assets.mjs  installs the supplied logo files (see tools/derive_brand_assets.py)
```

## Role-aware navigation

`nav.ts` lists the nine user destinations. Staff pages (Validation status, Clinical review, Knowledge admin)
appear only for the clinician and admin roles reported by `/auth/me`. **This is display only.** The server enforces
the roles on every page and API.

## Checks

| Command | What it checks |
|---|---|
| `npm run typecheck` | `tsc -b`, strict |
| `npm test` | Vitest component tests: emergency panel, citations (no similarity), composer, navigation roles, theme |
| `npm run contrast` | WCAG AA for all text and non-text token pairs, light and dark |
| `npm run build` | Production bundle |
| Browser demo | `p10_demo.js` (Playwright): 34 end-to-end checks, desktop and mobile, light and dark, no CSP violations or console errors |

## Development

```bash
cd frontend && npm ci && npm run build      # then run the Flask app as usual
```

The Vite dev server is not used, because the pages depend on Flask's session, CSRF and CSP. Rebuild after
changes.
