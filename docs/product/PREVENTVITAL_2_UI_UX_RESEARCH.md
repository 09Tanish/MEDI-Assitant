# PreventVital 2.0: interface and component research backlog

2026-12-25. **A list for later. Nothing here is authorized, scheduled, installed or built.** The plan made from it on 2026-12-27, also not yet approved: [PreventVital 2.0 master plan](PREVENTVITAL_2_MASTER_PLAN.md). The present interface stays the research prototype baseline.
The twelve packages carry the owner's names and order (R04, RG-09). They replace an earlier reconstruction by the developer; section 3 shows where its contents went.

## 1. Principle: visual summary first, detailed information on click

* A person sees their own values, where they belong in the body and how they changed before reading long text. Detail, then source, on demand.
* **The state is always visible:** where a value comes from, how old it is, whether it was confirmed, whether a text was clinically reviewed, whether data is invented.
* **Calm.** Colour is never the only sign. No green for "healthy": a value inside a laboratory's range does not show good health. Missing is shown as missing.
* **Emergency help is never behind a click:** 112 and Tele-MANAS 14416 look the same everywhere.
* Keyboard, screen reader, 320 px, large text, reduced motion, slow phones.

## 2. The twelve packages

| ID | Package | Would contain | Needs first |
|---|---|---|---|
| **UX-01** | Design system foundation | Colours, type, spacing, states, icons, one component catalogue, light and dark | Choice of base components |
| **UX-02** | Patient dashboard redesign | Overview, what is missing or old, next step; why something is switched off; **download of all own data; withdrawal of each consent; deletion of the account** | Test with patients; privacy review of wording |
| **UX-03** | Laboratory intelligence | Original page beside the values, checking and correcting, value cards without judgement | Test with people reading invented reports; clinical review |
| **UX-04** | Medical analytics | Trends with units, gaps and changes of method; one health timeline | Clinical review of what a chart may suggest |
| **UX-05** | Interactive 3D body explorer | Body, organs, link from a value to its place; a flat version for every phone | Licensed and reviewed drawings |
| **UX-06** | VITA visual intelligence | Answer cards, diagrams, source cards, clear "I do not know", follow-up questions | Clinical review; safety design for follow-ups |
| **UX-07** | Heart Health experience | General information, readiness, own readings | No score or risk figure without an approved method |
| **UX-08** | Preventive care experience | Appointments, reminders, general prevention; **for a study: enter the invitation code, see the own participation, withdraw at any time** | Approved content; ethics approval for study texts |
| **UX-09** | Mobile-first experience | Every page on real phones; **withdrawal, export and invitation code as easy as on a computer** | Devices |
| **UX-10** | Clinical workspace | **Double clinical review** (two verified reviewers, disagreement, withdrawal, expiry); **invitation management**; **emergency suspension** of one or all functions; release state, incidents, qualifications | Test with clinicians; an action such as suspension needs a clear second step but no delay |
| **UX-11** | Accessibility and localization | Screen reader tests, plain words, Hindi and Telugu, notices in listed languages | Testers, translators, clinical and legal reviewers |
| **UX-12** | Final usability and visual verification | Check of all pages with people, against the principle and the safety rules | Everything above; independent testers |

The pages in **bold** have a working and tested interface for programs (API) since [#39](../quality/CLINICAL_GOVERNANCE_CORRECTION.md) and no page of their own. The [privacy review](../regulatory/phase16/PRIVACY_AND_DATA_PROTECTION.md) says what the page for export has to add.

## 3. Older numbers

The [deferred product backlog](../quality/DEFERRED_PRODUCT_BACKLOG.md) numbered nineteen **proposals** UX-01 to UX-19 earlier. They keep their numbers there. To avoid mistakes call them "proposal 7", and the packages above "UX-07".

| Package | Proposals of the older list | Part of the earlier reconstruction |
|---|---|---|
| UX-01 | – | 1 Design system |
| UX-02 | 1, 2, 6, 9 | Dashboard; 10 Privacy, consent and account |
| UX-03 | 10, 15 | Cards for values; 8 Reports |
| UX-04 | 12 | 5 Charts and timelines |
| UX-05 | 11 | 4 Body and organ views |
| UX-06 | 3, 13, 14, 18, 19 | 6 Conversation; 7 Evidence and sources |
| UX-07, UX-08 | – | 9 Heart and prevention |
| UX-09 | 8, 17 | Phones, from 11 |
| UX-10 | – | 12 Staff workspace |
| UX-11 | 4, 5, 16 | 11 Access and languages |
| UX-12 | – | New |
| None | 7 (speed of importing, PO-06) stays in the [performance backlog](../audit/PERFORMANCE_BACKLOG.md) | – |

## 4. Components to look at

**Research candidates, not verified dependencies.** No licence, version, size, accessibility, security or maintenance was checked for this page, and none was installed for it. Some parts of the present interface belong to the same
families; that is no decision for 2.0. The purpose is what the project is generally known for.

| Candidate | Would be looked at for | Package | Main question |
|---|---|---|---|
| OrganUI | Organ and anatomy views | UX-05 | What is it exactly, who drew it, which licence, is the anatomy correct? |
| shadcn/ui | Base components copied into the project | UX-01 | How are later security fixes followed? |
| assistant-ui | Chat interface | UX-06 | Can it work without any outside service, with emergency help first? |
| Health Icons | Icons for health topics | UX-01, UX-03 | Licence; meaning understood in India? |
| Tremor | Dashboard blocks | UX-02, UX-10 | Overlap with Recharts; accessibility |
| Recharts | Charts | UX-04 | Gaps, unit changes, table for blind people |
| Radix UI | Accessible basic elements | UX-01 | One of Radix or React Aria, not both |
| React Aria | Accessible behaviour, languages | UX-01, UX-11 | As above |
| Motion | Movement | UX-01 | Needed at all? Reduced motion must be respected |
| React Three Fiber | 3D in the browser | UX-05 | Slow phones, battery, version without 3D |
| Drei | Helpers for React Three Fiber | UX-05 | Only with the line above |
| TanStack Table | Large tables | UX-03, UX-10 | Keyboard and screen reader |
| TanStack Query | Loading and refreshing data | All | Health data must disappear at sign-out |
| Astryx | Patterns for assistants | UX-06 | [Seen earlier as a pattern only](../../frontend/THIRD_PARTY_NOTICES.md); is its code needed? |
| Bklit UI | To be found out | UX-02, UX-04 | Purpose, maker and licence unknown to the developer |
| React Bits | Animated components | UX-01 | Effects distract; reduced motion; licence |
| Magic UI | Animated components | UX-01 | As above |
| 21st.dev | Collection of components by many authors | UX-01 | Licence and safety of **each** component; no code sent to an outside service |
| Storybook | Catalogue of components | UX-01, UX-12 | Development only, never in the release |
| PDF.js | Showing the original report | UX-03 | Untrusted files: isolation, updates, no script in PDF |

## 5. Designs to learn from

Public pages only. Learn principles; **do not copy** brand, pictures, texts, layouts or scoring methods. No statement that a product is medically correct.

| Reference | Question to study |
|---|---|
| Apple Health | How are very many kinds of readings ordered? |
| Function Health | How are many laboratory values shown without overload? |
| InsideTracker | How does one value connect to its history? |
| Eka Care | How are Indian reports and records handled? |
| Samsung Health | How does an overview stay readable on many sizes of phones? |
| Visible Body | How is anatomy made understandable? |
| Ada Health | How are questions asked one at a time, and limits stated? |
| Oura | How is a day summarized calmly? |
| WHOOP | How are trends shown over weeks? What should PreventVital avoid in scores? |
| NHS Design System | Plain words, page structure, "when to get help" |
| CMS Design System | Official health information and forms for the public |

## 6. Before any of this starts

1. The owner authorizes a first package.
2. For each candidate: author, licence for this use, maintenance, known weaknesses, size, accessibility, works offline, no contact with outside servers ([rule](../regulatory/phase16/LICENSING_REGISTER.md)).
3. The size limit and the content security policy stay, or a change is decided openly.
4. A small test with real people comes before a large build.
5. Texts that suggest a disease or a score can change the legal class of the product; the [classification](../regulatory/phase16/INTENDED_USE_AND_CLASSIFICATION.md) comes first.
6. **A new interface never makes an unapproved function available.** The server keeps every lock.
