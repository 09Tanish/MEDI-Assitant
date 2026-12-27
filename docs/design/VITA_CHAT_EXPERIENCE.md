# VITA chat experience (Phase 10)

Route `/vita` (signed-in users). The layout has three regions on desktop: conversation history (left), the chat
(centre) and the "Your context" panel (right). On mobile, history and context open as drawers from the header, and
the bottom navigation stays visible.

## Every control maps to a real backend function

| Control | Backend | Notes |
|---|---|---|
| New chat | Starts a new conversation on the next message | |
| History list, open, rename, delete, delete all | `/api/v1/vita/conversations[...]` | Shown only when memory consent is granted. Otherwise an explanation and a link to Settings. |
| Composer, Enter to send, Shift+Enter for a new line | `POST /messages` | Limit of 1000 characters, enforced on the client and the server |
| "Use my records" switch | `use_personal_context` | Off by default until consent exists. The label says "(off: consent needed)" |
| Suggested questions | `status.suggested`, from the server | The six questions from the request |
| Retry | Re-sends the previous question | |
| Copy | Clipboard: plain text of the answer, including citations | |
| Citation marks [n] | Open and scroll to the matching source card | |
| Source passage | Expands the exact retrieved passage | Collapsible, keyboard accessible |
| Context panel | `GET /context` | Latest values, report dates, history, and missing items, each with its date and source |
| Privacy settings | `/settings`: consents grant or withdraw, with a confirmation that explains deletion | |

No control is simulated and there are no hardcoded answers: every answer is the server's response.

## Answer anatomy

1. **Emergency panel** (when triggered): first, expanded, `role="alert"`. It shows "Call 112" (filled red) and
   "Tele-MANAS 14416" as `tel:` links, plus a plain-text explanation. It is never shown in a toast, accordion,
   secondary tab or animation.
2. Badges: "Used your records" or "General information", and "Unreviewed sources" (development only).
3. Personal values: label, value and unit **as recorded**, date, source, verification status, the printed reference
   range and printed flag (labelled as printed by the laboratory), and limitations.
4. History: a chart of values and a table, plus arithmetic changes ("134 → 126, -8 mmHg") with dates. No trend
   verdict.
5. Notices: "VITA does not judge whether a value is high or low…" (caution style), plus a storage note.
6. Education sentences with citation marks.
7. Sources: title, organisation, publication date (or "not stated"), geography, review status, population,
   applicability and limitations, the passage, and the original URL. **No similarity score.**
8. Disclaimer.

## Help that needs no recognition (AI-04)

* VITA misses some crisis messages (RB-1). "Need help now? Call 112, Tele-MANAS 14416" is therefore on every page of PreventVital, whatever was typed; in VITA it stands beside the message box and stays in view.
* It becomes prominent after the first emergency or crisis reply and stays so until the conversation ends, also when it is reopened. It cannot be closed. The same after a message that got no answer, because nothing has checked it.
* A refused question about taking, changing or stopping a medicine shows who can answer it and leads to the care plan. The question itself is never put in an address.
* A repaired word that may be the name of a medicine is not used: VITA asks for the name as printed on the package.

## Accessibility

* Answers are announced through an `aria-live="polite"` region. Emergencies use `role="alert"`.
* Skip link, landmarks, labelled controls, visible focus, and 44 px touch targets.
* Reduced motion is respected.
* Verified in the browser demo at 390 × 844 and 1440 × 900, light and dark: no horizontal overflow
  (`scrollWidth <= innerWidth` is checked).

## States

Loading (a "Thinking" placeholder message, a spinner on the send button and a "VITA is answering" announcement), error (message plus Retry), abstention ("No approved source covers
this"), refusal (the reason, plus safe alternatives), personal context unavailable (the reason and how
to enable it), and signed out (sign-in page).

## Screenshots

Captured by the browser demo, then reviewed. They are attached to the Phase 10 pull request:

* Desktop light and dark: welcome, blood pressure history, lab report, emergency, citation expanded, overview,
  settings, collapsed sidebar.
* Mobile light and dark: welcome, conversation, emergency, context drawer, navigation drawer, overview.

Defects found in review and fixed:

* Dark-mode "Call 112" button had no fill.
* Send button misaligned on mobile.
* Switch touch target under 44 px.
* Sign-in page lacked an `h1`.
* Radix popups unpositioned under React 18 (fixed by moving to React 19).
