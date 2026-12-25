# PreventVital 2.0: interface and component research backlog

2026-12-25. **A list of ideas for later. Nothing here is authorized, scheduled, installed or built.** The present interface stays the research prototype
baseline. The numbered proposals UX-01 to UX-19 in the [deferred product backlog](../quality/DEFERRED_PRODUCT_BACKLOG.md) are unchanged; this page groups them.

> **Please check section 2.** The owner asked to record "all 12 UX packages" discussed before. Their exact wording is **not in the repository and not in the
> messages available to the developer**. Names and contents below are a reconstruction from the owner's list of components and references and from the 19 recorded
> proposals. The owner's own wording replaces them when it is supplied.

## 1. Direction: show first, explain second

* **Visual first.** A person sees their own values, where they belong in the body and how they changed before reading long text.
* **One thought per screen.** Key point, then detail on demand, then the source.
* **The state is always visible:** where a value comes from, how old it is, whether the person confirmed it, whether a text was clinically reviewed, whether data is invented.
* **Calm, not alarming.** Colour is never the only sign. No green for "healthy": a value inside a laboratory's range does not show good health.
* **Missing is shown as missing,** never as good or bad.
* **Emergency help is always one step away** and looks the same everywhere: 112, Tele-MANAS 14416.
* **For everyone:** keyboard, screen reader, 320 px, large text, reduced motion, slow phones, later Hindi and Telugu.

## 2. Twelve packages (reconstructed)

| | Package | Contains | Recorded proposals | Needs first |
|---:|---|---|---|---|
| 1 | Design system | Colours, type, spacing, states, one component catalogue, light and dark | – | Choice of base components (section 3) |
| 2 | Patient dashboard | Own latest values, open tasks, what changed | UX-09 | Test with patients |
| 3 | Biomarker cards | Value, unit, printed range, date, source; opens to history | UX-10 | Clinical review; no judging of results |
| 4 | Body and organ views | Body map, organs, link from a value to its place | UX-11 | Licensed drawings, clinical review of each |
| 5 | Charts and timelines | Trends with units, gaps and method changes; one health timeline | UX-12 | Clinical review of what a chart may suggest |
| 6 | Conversation | VITA and MediBot: answer cards, diagrams, clear "I do not know" | UX-03, UX-13, UX-18, UX-19 | Clinical review of wording |
| 7 | Evidence and sources | Same source card on every page, review state, date | UX-14 | – |
| 8 | Reports | Original page beside the extracted value, checking and correcting | UX-15 | Test with real people reading invented reports |
| 9 | Heart and prevention | General information, readiness, own readings | – | Approved content; no score or risk figure without an approved method |
| 10 | Privacy, consent and account | Consent, export, deletion, "why is this switched off?" | UX-01, UX-02, UX-06 | Privacy review of wording |
| 11 | Access and languages | Screen reader tests, real phones, Hindi and Telugu | UX-04, UX-05, UX-08, UX-16, UX-17 | Testers, translators, clinical reviewers |
| 12 | Staff workspace | Reviews with two reviewers, release state, incidents, tables | – | Test with clinicians |

UX-07 is a matter of speed and stays in the performance backlog.

## 3. Components to look at

**Research candidates, not verified dependencies.** No licence, version, size, accessibility, security or maintenance was checked for this page, and none was installed for it.
Some small building blocks of the present frontend belong to the same families; that is no decision for 2.0. Where a purpose is given, it is what the project is generally known for.

| Candidate | Would be looked at for | Package | Main question |
|---|---|---|---|
| OrganUI | Organ and anatomy views | 4 | What is it exactly, who made the drawings, which licence, is the anatomy correct? |
| shadcn/ui | Base components copied into the project | 1 | How are later security fixes followed? |
| assistant-ui | Chat interface | 6 | Can it work without any outside service, and keep the emergency path first? |
| Health Icons | Icons for health topics | 1, 3 | Licence of each icon; meaning understood in India? |
| Tremor | Dashboard blocks | 2, 12 | Overlap with Recharts; accessibility of charts |
| Recharts | Charts | 5 | Gaps, unit changes, table alternative for blind people |
| Radix UI | Accessible basic elements | 1 | One of Radix or React Aria, not both |
| React Aria | Accessible behaviour, languages | 1, 11 | As above |
| Motion | Movement | 1 | Is it needed at all? Reduced motion must be respected |
| React Three Fiber | 3D in the browser | 4 | Slow phones, battery, alternative without 3D |
| Drei | Helpers for React Three Fiber | 4 | Only with the line above |
| TanStack Table | Large tables | 8, 12 | Keyboard and screen reader use |
| TanStack Query | Loading and refreshing data | all | Cached health data must disappear at sign-out |
| PDF.js | Showing the original report | 8 | Untrusted files: isolation, updates, no script in PDF |
| Storybook | Catalogue of components | 1 | Development only, never in the release |

## 4. Designs to learn from

Look at public pages only. Learn principles; **do not copy** brand, pictures, texts, layouts or scoring methods. Nothing here is a statement that a product is medically correct.

| Reference | Question to study |
|---|---|
| Apple Health | How are very many kinds of readings ordered? |
| Function Health | How are many laboratory values shown without overload? |
| InsideTracker | How does one value connect to its history? |
| Eka Care | How are Indian reports and records handled? |
| Visible Body | How is anatomy made understandable? |
| Ada Health | How are questions asked one at a time, and limits stated? |
| Oura | How is a day summarized calmly? |
| WHOOP | How are trends shown over weeks? What should PreventVital avoid in scores? |
| NHS | Plain words, page structure, "when to get help" |
| CMS | Official health information and forms for the public |

## 5. Before any of this starts

1. The owner confirms or replaces the twelve packages and authorizes a first one.
2. For each candidate: licence, maintenance, known vulnerabilities, size, accessibility, works offline, no contact with outside servers.
3. The bundle budget and the content security policy stay as they are, or a change is decided openly.
4. A small test with real people comes before a large build.
5. The backend keeps every lock. **A new interface never makes an unapproved function available.**
