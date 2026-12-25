# Laboratory validation protocol (CV-06, P-06)

> **Preparation only.** No study has been run, nobody has been appointed, nothing is approved. Every limit marked **proposed** comes from the
> developer and must be fixed, changed or rejected by the responsible person **before** data are seen.

Extends part 4 of the [analytical plan](../LAB_ANALYTICAL_VALIDATION_PLAN.md) and the letter `laboratory`, whose 8 decisions come first.
**Photos stay switched off in production** until section 6 is passed and approved.

## 1. What is known

Only synthetic and developer-made reports were read. On an unseen list 60 of 63 printed test names were recognised, 95.2% (target 98%, **not met**),
none wrongly. No real report and no consented photo has ever been read (AUD-03-005, AUD-03-004, W21, W23). Real performance is **unknown**.

## 2. Reports

| | Proposed |
|---|---|
| Number | At least 200 reports from at least 20 laboratories; at most 15 from one |
| Spread | Government, private chain and small laboratories; at least 4 regions of India; blood count, sugar, HbA1c, lipids, kidney, liver, thyroid |
| Form | 100 text PDFs, 60 scans, 40 many-page or unusual tables. Photos separately, section 6 |
| Must be present | Missing values, "<" and ">", ranges by sex or age, flags printed by the laboratory, Indian digit grouping, repeated tests, comments, two tests with like names |
| Left out | Children, pregnancy (separate decision), reports that name a rare disease and so could identify the person |

About 15 results in a report give about 3,000 results. Results of one report resemble each other; with a similarity of 0.1 they count like
1,250. No serious error among them would put the upper limit near 0.3%.

## 3. Collection and removal of identity

1. Ethics approval, data agreement with each laboratory, privacy opinion (R-4). **Before that not one page is collected.** [LEGAL]
2. Source: reports with the person's consent for this purpose, or left-over reports released under the ethics committee's decision.
3. **At the laboratory**, by its own staff: name, address, phone, identity numbers, codes and QR codes, doctor, signatures, sample
   numbers removed; dates moved by one hidden number of days for each person; age given as a 5-year band, over 85 as "85+".
4. A second person checks each page **as a picture**, and the file's hidden data and text layer. One missed identifier: the batch goes back.
5. Storage encrypted, on a server for the study only, named persons, access recorded. Not in the repository, not on private devices, **no
   outside reading or AI service**, no contents in logs. Deleted at the date fixed in the approval.
6. The key between code and person never leaves the laboratory; withdrawal of consent goes through it.

## 4. What is true: two readers and a third

Two trained readers type each report alone, from the picture, without seeing the software's result: name as printed, value as printed, unit, range,
condition of the range, flag, method, date, missing marks. A laboratory physician decides differences and checks a random 10% where both
agree. Reported: agreement of the readers for each field. What nobody can read is marked "unreadable"; the software is then right only if it asks.

## 5. Results

| Measure | Definition | Pass (proposed) |
|---|---|---|
| **Serious error without warning** | Wrong number, decimal point, unit, test or person, shown without asking for a check | None; upper limit 0.5% or less |
| Report complete | Lines of the report found, or the person told that lines are missing | 98% of lines; **every** incomplete report says so |
| Test recognised | Right test | 98%, none matched to a wrong test |
| Value | Exactly as printed | 99% of recognised lines |
| Unit | As printed; missing stays missing | 99%, none invented |
| Range | Same limits and condition; missing stays missing | 98%, none invented |
| Direction | High, low or inside, against the printed range | All right where a range was read |
| Missing result | "Not done", "awaited" are not a number and not normal | All |
| Uncertain reading | Of the wrong readings, the share that asked for a check | Reported with range; serious ones all |
| Too many warnings | Right readings that asked for a check | Reported; more than 20% makes people stop reading them |
| Other papers | Invoices, prescriptions, mixed persons | None taken as this person's results |

Results are given for each laboratory, kind of file and field. One laboratory with a serious error is named to the committee even when the total passes.

**Confirmation by the person** cannot be left out in any mode. P-05 measures whether people *notice* seeded errors. The confirmation is not
counted as a control until that is shown.

**Trend charts**, 50 synthetic series judged by a laboratory physician and tested in P-04: same test, unit and method only; gaps stay gaps; a corrected
value replaces the old one in the picture and the old stays in the history; changed ranges are visible; no colour or word says "good" or "bad"; no line is
drawn beyond the last value. Pass: none misleading for the physician.

## 6. Photos

At least 100 consented photos of paper reports, 10 or more phones, 5 light conditions, folded and slanted. Pass (proposed, from AUD-03-004): 95% of rows
read and **no** serious error without warning; unreadable photos are refused with a reason. With 100 photos of about 15 rows a result of none
is still only a limit near 0.6%, so the officer may ask for more. Until recorded approval the switch stays off.

## 7. Stop

One person's data seen by somebody not named: stop, privacy lead. A serious error without warning: that file kind stops, the officer decides. More than 2% serious differences
between the readers after settling: retrain the readers and type again.
