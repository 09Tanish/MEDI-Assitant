# Phase 18C evidence acquisition (gap-driven)

Date: 2026-12-20. Manifest: `knowledge/manifests/phase18c_public_sources.json` (155 sources).
Discovery tools: `tools/discover_phase18c_sources.py` (government patient-education pages) and
`tools/discover_phase18c_india.py` (Indian open-access articles). Acquisition used the existing pipeline
(`flask --app app preventvital knowledge acquire`), which re-checks host allow-lists, licences and, for PubMed Central
articles, the CC BY licence and the retraction flag. No paywall, robots rule or bot check was bypassed.

## 1. How sources were chosen

The gap backlog (`knowledge/evidence/gap_backlog.json`) lists condition × dimension cells that have no evidence.
Discovery crawled index pages of four public-domain or copyright-free US federal sites. It mapped each page to
conditions with an explicit path/keyword table (`PATH_TOPICS`) and then chose pages greedily, taking first the page
that closes the most missing cells. Every mapping was then read by an engineer. Pages that were mapped wrongly are
listed in the tool's `REJECTED` table with a reason and are not in the manifest. Examples:

- childhood tumour pages, which were mapped to adult cancers;
- the MEN1 page, which was mapped to type 1 diabetes;
- the porphyria page, which was mapped to liver disease;
- bile-duct and pancreatic neuroendocrine pages, which were mapped to other cancers.

The childhood kidney cancer page was found after acquisition. It was removed from the manifest, the corpus and the
acquisition log.

| Host | Pages | Licence basis (recorded per source) |
|---|---|---|
| www.cancer.gov (NCI) | 57 | Free of copyright; credit NCI; text only, graphics excluded |
| www.cdc.gov | 47 | Public domain (US federal work); third-party images excluded |
| www.nimh.nih.gov | 10 | Public domain (NIMH/NIH); cite NIMH; text only |
| www.niddk.nih.gov | 3 | Copyright free; acknowledge NIDDK |
| pmc.ncbi.nlm.nih.gov (Indian studies) | 38 | CC BY (PMC Open Access subset), checked per article at acquisition |

All of these are patient-education or general-audience pages, or peer-reviewed articles. None is Indian national
guidance. US pages record "US-specific; not Indian guidance" as a limitation.

## 2. Indian evidence (priority)

E-utilities searched PubMed Central for each condition still lacking India-specific evidence. The query required:

- the condition's title terms;
- "India" or "Indian" in the title;
- the `"cc by license"[Filter]`.

Abstracts were read by an engineer and one article per condition was chosen by hand. The 38 chosen articles are
mostly hospital case series, cross-sectional studies, national surveys (NFHS/LASI analyses), narrative reviews and
two Indian consensus statements (urological cancers; advanced renal cell carcinoma). Each is recorded with:

- `geography: india`;
- its study type;
- `clinical_applicability`;
- the limitation "not national guidance".

Single-centre studies describe one hospital's patients and are not population estimates.

Replacements after reading the first shortlist:

- coeliac disease: an editorial was replaced by a narrative review (PMC3875923);
- rheumatoid arthritis: an article without a PubMed id (needed for retraction monitoring) was replaced by PMC13347897;
- skin cancer: a mostly mucosal-melanoma study was replaced by a study of skin squamous-cell carcinoma (PMC2807710).

No suitable open-access Indian article was found for hypotension, myocarditis or gout. These conditions still lack
India-specific evidence. India-specific evidence now exists for 85 of the 88 conditions.

## 3. Hosts that could not be used

The owner approved adding eight hosts to the environment allow-list for this phase. The results were:

| Host | Result | Action |
|---|---|---|
| www.nimh.nih.gov | Reachable; public-domain policy confirmed | Used (10 pages); added to `ALLOWED_HOSTS` with the policy quote |
| www.ninds.nih.gov | HTTP 403 to automated requests | Not used; not bypassed |
| www.niams.nih.gov | Cloudflare bot challenge | Not used; not bypassed |
| www.nia.nih.gov | AWS WAF human verification | Not used; not bypassed |
| www.acc.org, diabetes.org | Copyrighted society content; no reuse permission | Not acquired |
| www.cochranelibrary.com | Copyrighted reviews (abstracts only) | Not acquired |
| www.ebi.ac.uk (Europe PMC) | Used only by the retraction monitor (metadata) | No content acquired |

Neurology (NINDS), musculoskeletal and skin (NIAMS) and ageing (NIA) topics therefore remain weaker than planned. The
OCR hosts (PaddleOCR, OpenCV) are deferred to Phase 21B and were not contacted.

## 4. Result (coverage, unchanged method)

Coverage is measured with `preventvital/knowledge/coverage.py`. The method, weights, 88 × 40 denominator and 7
not-applicable cells are unchanged from Phase 18B.

| Measure | Phase 18B | Phase 18C |
|---|---|---|
| Complete cells | 1,243 | 1,514 |
| Partial cells | 118 | 126 |
| Missing cells | 2,159 | 1,880 |
| Unweighted | 35.3% | 43.0% |
| Weighted | 38.1% | 45.2% |
| Tier 1 | 47.8% | 49.6% (595/1,200) |
| Historical 71-condition denominator | — | 44.3% (weighted 47.3%) |

The interim target of 60% unweighted is **not met**, and neither are the 80%, 85% and 95% research targets.
"Emergency warning signs" and "when to see a provider" remain the weakest patient-safety dimensions: 18 and 16
conditions complete respectively. Most of the remaining missing cells need society guidelines or Indian national
documents that cannot be acquired under the licence rules (see `docs/research/SOURCE_ACCESS_AND_LICENSING.md`).

Coverage counts source presence by dimension. It is not a measure of clinical adequacy. All Phase 18C sources are
`not_reviewed`.

## 5. Retraction status of the new articles

A scheduler tick was run with `--force` on 2026-12-20. It checked 149 records against Crossref (148/148), Europe PMC
(149/149) and PubMed (2/2), with no failures. Results:

- **No retraction.**
- 13 correction signals, all `review_signal` (not quarantined). Twelve were known before.
- One correction notice is new and concerns a Phase 18C article: 10.1002/bco2.440, PMID 39539560, the Indian
  urological-cancer consensus. It was published before acquisition. It is a reviewer item: check whether the
  acquired PMC text includes the correction.
