# Regulatory classification — preliminary analysis (Phase 9B)

Status key: **[VERIFIED]** checked here · **[PROPOSED]** · **[PENDING]** · **[UNAVAILABLE]** · **[LEGAL]**.

> **This is not legal advice and not a regulatory determination.** It was written by the development team to
> prepare questions for a regulatory professional. PreventVital has **no** CDSCO registration, licence,
> classification decision or certification of any kind. The regulator's current text and guidance must be read
> before any decision; the CDSCO website was not consulted from the development environment, so no section,
> notification or date is quoted here **[LEGAL]**.

> **Continued on 2026-12-25** in the [Phase 16 papers](phase16/INTENDED_USE_AND_CLASSIFICATION.md), which are newer. The column "Live?" below describes phase 9B; since the
> [governance correction](../quality/CLINICAL_GOVERNANCE_CORRECTION.md) every medical function except the emergency help is locked in production.

## 1. Framework [PROPOSED summary, to be confirmed]

In India, medical devices — including software intended for a medical purpose — are regulated under the Medical
Devices Rules, 2017 (MDR 2017), made under the Drugs and Cosmetics Act, 1940, and administered by the Central Drugs
Standard Control Organisation (CDSCO). MDR 2017 uses risk classes A (low) to D (high). Whether a given software
function is a "medical device" depends on its **intended purpose** (diagnosis, prevention, monitoring, treatment
or alleviation of disease) as stated by the manufacturer **[LEGAL: confirm definitions and any software-specific
notification or classification list in force]**.

International reference points the analysis may draw on: the IMDRF Software as a Medical Device (SaMD) framework,
which categorises SaMD by the significance of the information (treat or diagnose / drive clinical management /
inform clinical management) and the state of the healthcare situation (critical / serious / non-serious).

### Final guidance of July 2026, from summaries [UNVERIFIED, LEGAL]

The CDSCO published a guidance document on medical device software, number CDSCO/MD/GD/MDSW/01/2026, reported to be dated 21 July 2026
([document](https://www.cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/Guidance-document-on-Medical-Device-Software-under-MDR-2017.pdf)).
Its server dropped every connection from the development environment on 2026-12-24, so **the text has not been read**. Law firms and
consultants ([Nishith Desai](https://www.nishithdesai.com/research-and-articles/hotline/pharma-healthcare-update/from-code-to-compliance-decoding-indias-medical-device-software-guidance-15623),
[LexCounsel](https://lexcounsel.in/newsletters/cdsco-publishes-guidance-on-medical-device-software-under-mdr-2017/),
[Mondaq](https://www.mondaq.com/india/healthcare/1826286/cdsco-publishes-guidance-on-medical-device-software-under-mdr-2017)) report the points
below. They are leads for the professional, not findings.

| Reported point | Why it matters here |
|---|---|
| "General wellness software" is outside, if its stated purpose names no disease and it does not screen, monitor, alert or manage disease | Vital Score, prevention programs and heart risk name diseases. One claim in an advertisement may be enough |
| Software that only stores or transfers patient information is generally outside | Storing reports may be outside; explaining results may not |
| Software of one's own is classed A to D by the condition and the weight of its result for a decision | Every function in the register needs its own answer |
| A list of all software parts is required | The project has pinned versions but produces no such list |
| The guidance is said to connect to the national health records (ABDM) | Leaving ABDM out may not be the owner's choice alone (AUD-07-006) |

## 2. Function-by-function analysis [PROPOSED]

Using the draft intended use (`docs/clinical/INTENDED_USE.md`) and the claim register
(`docs/clinical/CLINICAL_CLAIMS_REGISTER.md`):

| Function | Claim category | Medical purpose? (preliminary) | IMDRF view (preliminary) | Live? |
|---|---|---|---|---|
| General health education (MediBot, knowledge answers) | education | Likely not, if non-personalised and not used to diagnose or treat **[LEGAL]** | Generally outside SaMD | yes |
| Personal health record organisation (lab extraction, vitals log) | PHI organisation | Likely not, if it only stores and displays the user's own data without interpretation **[LEGAL]** | Generally outside SaMD | yes |
| Emergency signposting | emergency recognition | **Uncertain.** It recognises possible emergencies from text, but only directs to emergency services | Possibly "inform" + "critical" if regarded as SaMD | yes (safety net) |
| Lab interpretation rules | CDS | Likely yes (interprets results for an individual) | Inform/drive, serious | **no** (gated) |
| Vital Score | wellness | Depends on wording: a general wellness summary vs. a disease-risk indicator **[LEGAL]** | Possibly inform, non-serious | **no** (gated) |
| Health risk rules / CVD risk | risk prediction | Likely yes (prevention, individual risk) | Inform, serious | **no** |
| Program matching | CDS | Possibly (prevention for an individual) | Inform | **no** (gated) |
| Diagnosis, medication advice | — | Yes | — | **prohibited** |

## 3. What the software already does to stay within the analysed scope [VERIFIED]

* Personalised clinical functions are refused in production until the `regulatory_assessment` and `authorization`
  gates (decided by an administrator after the regulatory review) are recorded (`governance/capabilities.json`).
* Prohibited claims (diagnosis, "clinically validated", "CDSCO approved / ISO certified") are scanned out of
  user-facing text (`tests/assurance/test_registry.py`).
* Change control records every change to safety-relevant code (`docs/quality/CHANGE_CONTROL.md`), which a future
  regulatory submission would need.

## 4. Questions for the regulatory professional [PENDING]

1. Is emergency signposting from free text, as implemented, a medical-device function under MDR 2017? If so, which
   class, and what is required to keep offering it?
2. Under what wording would a Vital Score be a wellness feature rather than a device function?
3. Which class would lab interpretation, CVD risk and program matching most likely fall into?
4. Does the DPDP Act 2023 or any health-data rule impose requirements beyond those in the PIA?
5. What clinical-investigation requirements apply to studies P-01 to P-10?
6. Do the five reported points of the final guidance hold, and what follows for each function?

The form for the answers is made by `tools/review_kit.py` (role `regulatory`).

## 5. Consequences for the January 2027 MVP [PROPOSED]

Ship only the functions already live, described only with their registered claims (education, record
organisation, emergency signposting). Do not enable any gated function until question 1–3 answers are recorded as
`regulatory_assessment` gate decisions.
