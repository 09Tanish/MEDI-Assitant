# Patient comprehension design (Phase 12, §13, §16, §17)

## Layered explanation

| Layer | Where | Content |
|---|---|---|
| Glance | Home and the top of "Understand Your Report in 2 Minutes" | Counts by comparison state, laboratory flags first, missing information |
| Result | Each result card ("My result" tab, the default) | One plain sentence: value, printed range, arithmetic comparison, and what it does **not** mean |
| Learn | "What it measures" tab | Approved-source education with numbered citations, illustration (labelled not clinically reviewed) |
| Act | "Discuss" tab | Neutral questions for a healthcare professional. No diagnosis, no medication advice |
| Ask | Ask VITA menu | Six pre-filled questions. The person sends them; VITA answers from its Phase 11 tools |

## Wording rules

* Name the frame: "the range printed by the laboratory", never "normal".
* Within: "Your confirmed value is inside the range printed by the laboratory (…). This is an arithmetic
  comparison. It does not prove good health."
* Outside: "Your confirmed value is above/below the range printed by the laboratory (…). This is an arithmetic
  comparison, not a diagnosis. How far above says nothing about how serious it is."
* Unavailable: "No comparison was made:" plus the reason ("No range printed", "Different unit", …), then "Missing
  information is not treated as a good or a bad result."
* Change: the signed difference with its unit and dates, stated as arithmetic and not as an assessment.
* Critical (only when the laboratory printed a critical flag): "The laboratory marked this result as critical.
  Contact your doctor or the laboratory promptly. If you feel unwell, call 112."
* Short sentences; terms explained in place (`MedicalGlossaryTooltip`).

## Simple and Detailed views (§16)

The **same information** is available in both views. Detailed only changes what is open by default:

| Element | Simple (default) | Detailed |
|---|---|---|
| Chart data tables | Behind "Show as a table" | Open |
| Method and limits on result cards | Collapsed ("Method and limits") | Open |

Value, unit, printed range, flag, comparison, date, provenance, previous result and citations are shown in both
views.

A test (`phase12.test.tsx`) checks that the table exists and opens in Simple view.

## Contextual VITA (§17)

`AskVitaActions` links to `/vita?ask=<question>`. The question contains only the test name: no values, dates or
identifiers go into the URL. The question is placed in the composer and **not sent automatically**. VITA then uses
its existing consent checks (health data storage and lab report processing must be granted to read records), its
14 authorised Phase 11 tools, and its "Records used" panel. No generative model is activated by Phase 12, and
model reasoning is not shown.

## What is deliberately absent

Diagnoses, condition likelihoods, medication advice, organ scores, "good/bad" labels, improvement or deterioration
verdicts, severity by distance from the range, invented appointments, and anything from the Phase 22 list (body
explorer, timeline, doctor preparation, PDF export, clinician sharing, regional languages, learning centre, audio).
