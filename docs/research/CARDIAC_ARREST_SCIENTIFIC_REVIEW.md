# Cardiac arrest: scientific review and limits of prediction (CR-06)

This adds to `CARDIAC_ARREST_EVIDENCE_REVIEW.md` and `CARDIAC_ARREST_SAFETY.md`. The emergency pathway is unchanged.
Not reviewed by a clinician [CLINICAL].

**Conclusion: PreventVital does not predict cardiac arrest, for anyone, at any time.** The release register lists it as a
prohibited capability (`cardiac_arrest_prediction`), and no configuration can switch it on.

## Terms

| Term | Meaning |
|---|---|
| Heart attack (myocardial infarction) | Blood flow to part of the heart muscle is blocked. The person is usually awake. |
| Sudden cardiac arrest | The heart suddenly stops pumping. The person collapses, does not respond, and does not breathe normally. |
| Sudden cardiac death | Death that follows a cardiac arrest that was not reversed. |
| Ventricular arrhythmia | A dangerous rhythm from the lower chambers. It is one common mechanism of cardiac arrest. |

A heart attack can cause a cardiac arrest, but they are not the same event. Both need 112.

## What the evidence says

- **It is rare in any one year.** Sudden cardiac death affects about 0.03% to 0.10% of the general population each year
  (PMID 35041932). At rates this low, most people flagged by even a good model would never have an arrest.
- **Models exist, but not for this use.** A systematic review found 15 general-population studies, all from Europe or the
  United States (PMID 38572495). The ARIC and CHS model (PMID 27542394) needs an ECG and laboratory tests.
- **No Indian model was found.**
- **In South India, most cases traced back to heart attack.** One hospital-based autopsy series attributed 87% of sudden
  cardiac deaths to myocardial infarction (PMID 27924759). It is a single centre, so it may not represent India.
- **Structural and inherited disease matter most in younger people.** Examples are hypertrophic cardiomyopathy and
  long QT syndrome. Assessing them needs specialists, an ECG and imaging. HCM Risk-SCD (PMID 24126876) is only for people already diagnosed.

## Why cardiovascular risk equations are not reused

Globorisk, WHO, PCE and similar models predict heart attack, stroke or cardiovascular death over about ten years. Cardiac
arrest is a different outcome, with different causes and timing. Relabelling one as the other would be false.

## What PreventVital does instead

1. **Emergency first.** Possible arrest or heart attack goes to 112 before any other answer.
2. **Education:** how to recognise collapse, start CPR and use an AED, from sources already reviewed for the pathway.
3. **Prevention:** blood pressure, tobacco, diabetes and cholesterol, because most cases follow coronary disease.
4. **Referral:** fainting during exercise, or a family history of sudden death at a young age, is a reason to see a
   doctor. PreventVital does not score it.
