# Indian rules: what applies, what was read (RG-02)

> **Prepared by the developer. Not legal advice, not a decision of an authority, no statement of compliance.** A qualified professional has to check every line. [LEGAL]

As of 2026-12-25. The single requirements with evidence and gaps are in the [readiness matrix](READINESS_MATRIX.md) (RR-01 to RR-30).

## 1. Texts, dates and force

| Text | Published | In force | Changes seen | Force | Read here |
|---|---|---|---|---|---|
| [Medical Devices Rules 2017](https://www.iitm.ac.in/sites/default/files/Others/medicaldevicesrules2017.pdf), G.S.R. 78(E) | 31 Jan 2017 | 1 Jan 2018 | See section 2 | **Binding** | A copy at an Indian institute; **not checked against later amendments** |
| Notification S.O. 648(E): software and all other devices | 11 Feb 2020 | 1 Apr 2020 | A court case against it was found; its result was not | **Binding** | No, only [a summary](https://trilegal.com/knowledge-repository/medical-devices-including-software-used-for-disease-prevention-to-be-regulated-as-drugs/) |
| [Guidance on medical device software](https://www.cdsco.gov.in/opencms/export/sites/CDSCO_WEB/Pdf-documents/Guidance-document-on-Medical-Device-Software-under-MDR-2017.pdf), CDSCO/MD/GD/MDSW/01/2026 | 21 Jul 2026 (draft 21 Oct 2025) | – | – | **Final guidance**, explains the rules | **No.** Three official addresses broke off every connection |
| [Digital Personal Data Protection Act 2023](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf), No. 22 of 2023 | 11 Aug 2023 | By notification, in steps | None found | **Binding** | Yes |
| [DPDP Rules 2025](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf), G.S.R. 846(E) | Gazette of 13 Nov 2025, signed 14 Nov | Rules 1, 2, 17 to 21 at once; rule 4 after one year; **rules 3, 5 to 16, 22, 23 after 18 months: about 13 May 2027** (calculated) | None found by search | **Binding** | Yes, with all schedules |
| IT Act 2000 s.43A and rules of 2011 on sensitive personal data | 2011 | Until section 44(2) of the DPDP Act removes it | – | **Binding** | No |
| [CERT-In Directions](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf) | 28 Apr 2022 | 60 days later | None checked | **Binding** | Yes |
| [ICMR guidelines on AI in health](https://www.icmr.gov.in/guidelines) | 2023 | – | "Living document" | Guidance; what a committee demands is binding for a study | Yes |
| [ICMR National Ethical Guidelines](https://www.icmr.gov.in/guidelines) | 2017 | – | Still the edition listed today; addenda 2024 and 2025 | As above | No, only the list |
| ICMR guidelines on one review for several sites | 2026 | – | – | Guidance | No, only the list |
| ABDM Health Data Management Policy | Dec 2020 | – | [Draft version 2](https://iapp.org/news/a/indias-nha-updates-draft-health-data-management-policy/) of 23 Apr 2022; **whether it became final was not found** | Binding for those who join | No, the site refused |
| ABDM sandbox guide for users of health data, [version 2.5](https://sandboxcms.abdm.gov.in/uploads/M3_Dcoument_03_03_2025_faf0c9aecb.pdf) | 3 Mar 2025 | – | – | Technical condition of joining | From a search only |

"None found" is the result of a search, not proof. The professional has to work with the gazette of the day.

## 2. Medical devices: changes after 2017

Known from searches and commentaries, **not read in the original**:

| Change | State | Touches PreventVital? |
|---|---|---|
| G.S.R. 743(E) and 744(E), 14 Aug 2026: second and third amendment 2026 ([commentary](https://www.corpseed.com/law-update/medical-devices-third-amendment-rules-2026-qms-testing-labs-eu-devices)) | Final | Mostly labels, sterile products and quality system for the lowest class. To be checked |
| G.S.R. 515(E), 23 Jun 2026: times for licences ([commentary](https://cliniexperts.com/regulatory-update/2026-06-23-515e-draft-notification-regarding-amendment-under-medical-devices-rules-2017/)) | **Draft**, not a duty | Only with a licence application |
| Amendments 2018 to 2025 | Not listed here | To be supplied by the professional |

## 3. Clinical investigation, from the copy of 2017

* No clinical investigation of a new device without permission (rule 49). Application form MD-22, permission MD-23, decision within 90 days (rules 51, 52).
* Before the first person: approval of an ethics committee and registration in the national trial register (rule 53). Yearly report, care and compensation for injury.
* A serious event is reported within 48 hours of the event, with an analysed report within 14 days. A licence holder reports a suspected unexpected serious event within 15 days.
* The academic exception covers only **licensed** devices; its data cannot support a licence (rule 51(3)).
* New kinds of devices: permission MD-27, safety reports every six months for two years, then every year for two (rules 64, 65).

Whether any of this applies depends on the answer to RG-B02.

## 4. Personal data: the points that change something

1. **Notice** stands alone, lists the data and the purposes one by one, and links to withdrawal, rights and complaint to the Board. A person can ask for it in a listed Indian language.
2. **Breach:** no minimum size. Each affected person without delay; the Board without delay and in detail **within 72 hours**.
3. **One year:** rule 8(3) asks for personal data, traffic data and logs to be kept at least one year for listed purposes of the State; an example in the rule includes a person who deleted her account. PreventVital deletes at once.
   **The two do not fit together** (RG-B07). [Commentators](https://techlawforum.nalsar.ac.in/privacy-with-a-footnote-data-retention-under-the-dpdp-framework/) see the same tension with the duty to erase.
4. **Complaints** are answered within at most 90 days. The period belongs to complaints; for requests of access and deletion the operator publishes its own.
5. **Children** are all under 18. The exception for health services names clinical establishments and health professionals; a consumer application is probably not one.
6. **Longer inactivity periods** of the third schedule concern large shops, games and social networks, not PreventVital.

## 5. National health network (ABDM)

Joining is a choice today. It would need an explicit, limited, withdrawable consent for each exchange, a test in the sandbox and a certificate of the authority. PreventVital is **not connected and not conformant**
([preparation](../../standards/ABDM_INTEROPERABILITY_PREPARATION.md)). Decided so far: if ever, as receiver, not as author of laboratory reports. Reports about the July guidance say that it points to ABDM; that must be read.

## 6. Open legal questions

1. Is any function a device, and is the pilot a clinical investigation? ([list](INTENDED_USE_AND_CLASSIFICATION.md), section 5)
2. What exactly must be kept for a year under rule 8(3): everything, or only what an authority may ask for? How does that fit with withdrawal of consent for health data?
3. Which duties hold today, before May 2027, under section 43A and the rules of 2011?
4. Is consent the right basis for every purpose? What is the basis for the open chat, the audit list and incident reports?
5. How is age checked without collecting more data? What about a child who writes to the open chat in an emergency?
6. Does an incident such as one wrong access count for both CERT-In (6 hours) and the Board?
7. May logs and backups lie abroad if a copy lies in India?
8. Can a study use the research exemption while the service still speaks to the same person?

**Not examined at all:** telemedicine practice rules, law on advertising of remedies, consumer protection, clinical-establishment and state health rules, medical-record keeping by clinicians, accessibility law, tax and company law.
