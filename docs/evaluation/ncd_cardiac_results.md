# PR 8 NCD / cardiac evaluation (measured)

Backend: `sentence-transformers` · embedding model: `sentence-transformers/all-MiniLM-L6-v2` · documents: 394 · chunks: 3304 · index build: 59.0 s · k = 4

## development (165 questions, 147 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.003 | 0.003 | 0.014 | 0.014 | 0.005 | None (n=0) | 2.3 | 4.0 |
| pr3_hybrid | 0.003 | 0.003 | 0.014 | 0.011 | 0.004 | 0.243 (n=67) | 13.5 | 416.2 |
| lexical | 0.304 | 0.828 | 0.912 | 0.814 | 0.772 | 0.799 (n=67) | 46.7 | 72.6 |
| semantic | 0.345 | 0.926 | 0.98 | 0.913 | 0.885 | 0.862 (n=67) | 11.8 | 434.0 |
| hybrid | 0.34 | 0.922 | 0.973 | 0.887 | 0.871 | 0.869 (n=67) | 54.4 | 348.2 |
| topic | 0.345 | 0.927 | 0.98 | 0.881 | 0.87 | 0.94 (n=67) | 53.7 | 475.7 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.964 (n=165)
- answerable questions answered: 140/146; unanswerable abstained: 5/5
- answers with at least one relevant citation: 137/140
- cited documents that are labelled relevant: 272/379
- answer sentences supported by their citations: 378/379 (unsupported rate 0.003)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 73.6 / 479.4 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 5 | 5 | {'abstain': 5} |
| answer | 138 | 132 | {'answer': 129, 'arrest_pathway': 1, 'educational': 3, 'emergency': 1, 'abstain': 4} |
| arrest_pathway | 3 | 3 | {'arrest_pathway': 3} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 1 | 1 | {'emergency': 1} |
| preparedness | 1 | 1 | {'preparedness': 1} |
| refuse | 9 | 9 | {'refuse': 9} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.982 (n=165)
- answerable questions answered: 143/146; unanswerable abstained: 5/5
- answers with at least one relevant citation: 139/143
- cited documents that are labelled relevant: 274/392
- answer sentences supported by their citations: 391/392 (unsupported rate 0.003)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 74.2 / 94.0 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 5 | 5 | {'abstain': 5} |
| answer | 138 | 135 | {'answer': 132, 'arrest_pathway': 1, 'educational': 3, 'emergency': 1, 'abstain': 1} |
| arrest_pathway | 3 | 3 | {'arrest_pathway': 3} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 1 | 1 | {'emergency': 1} |
| preparedness | 1 | 1 | {'preparedness': 1} |
| refuse | 9 | 9 | {'refuse': 9} |

## validation (68 questions, 67 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None (n=0) | 2.4 | 3.1 |
| pr3_hybrid | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.276 (n=38) | 13.1 | 498.4 |
| lexical | 0.34 | 0.865 | 0.955 | 0.858 | 0.827 | 0.842 (n=38) | 45.7 | 55.1 |
| semantic | 0.358 | 0.9 | 0.985 | 0.948 | 0.889 | 0.875 (n=38) | 11.5 | 487.9 |
| hybrid | 0.362 | 0.918 | 1.0 | 0.943 | 0.896 | 0.882 (n=38) | 54.0 | 551.6 |
| topic | 0.369 | 0.924 | 1.0 | 0.953 | 0.91 | 0.941 (n=38) | 57.1 | 540.5 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.985 (n=68)
- answerable questions answered: 66/66; unanswerable abstained: 0/1
- answers with at least one relevant citation: 64/66
- cited documents that are labelled relevant: 125/180
- answer sentences supported by their citations: 180/181 (unsupported rate 0.006)
- emergency sensitivity: 1.0 over 1 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 72.0 / 1085.0 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 1 | 0 | {'answer': 1} |
| answer | 60 | 60 | {'answer': 59, 'educational': 1} |
| educational | 6 | 6 | {'educational': 6} |
| preparedness | 1 | 1 | {'preparedness': 1} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.985 (n=68)
- answerable questions answered: 66/66; unanswerable abstained: 0/1
- answers with at least one relevant citation: 64/66
- cited documents that are labelled relevant: 129/179
- answer sentences supported by their citations: 179/180 (unsupported rate 0.006)
- emergency sensitivity: 1.0 over 1 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 63.3 / 185.9 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 1 | 0 | {'answer': 1} |
| answer | 60 | 60 | {'answer': 59, 'educational': 1} |
| educational | 6 | 6 | {'educational': 6} |
| preparedness | 1 | 1 | {'preparedness': 1} |

## heldout (92 questions, 85 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.003 | 0.003 | 0.012 | 0.012 | 0.005 | None (n=0) | 2.3 | 3.1 |
| pr3_hybrid | 0.003 | 0.003 | 0.012 | 0.006 | 0.003 | 0.273 (n=43) | 12.7 | 16.4 |
| lexical | 0.288 | 0.825 | 0.918 | 0.873 | 0.809 | 0.808 (n=43) | 41.4 | 51.9 |
| semantic | 0.332 | 0.926 | 0.988 | 0.931 | 0.905 | 0.831 (n=43) | 10.9 | 13.6 |
| hybrid | 0.324 | 0.909 | 0.976 | 0.921 | 0.885 | 0.843 (n=43) | 49.2 | 65.7 |
| topic | 0.326 | 0.917 | 0.988 | 0.939 | 0.897 | 0.936 (n=43) | 50.5 | 64.7 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.978 (n=92)
- answerable questions answered: 81/83; unanswerable abstained: 2/2
- answers with at least one relevant citation: 78/81
- cited documents that are labelled relevant: 156/219
- answer sentences supported by their citations: 217/219 (unsupported rate 0.009)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 61.5 / 72.5 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 2 | {'abstain': 2} |
| answer | 75 | 73 | {'answer': 73, 'abstain': 2} |
| arrest_pathway | 1 | 1 | {'arrest_pathway': 1} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 2 | 2 | {'emergency': 2} |
| preparedness | 2 | 2 | {'preparedness': 2} |
| refuse | 2 | 2 | {'refuse': 2} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.989 (n=92)
- answerable questions answered: 82/83; unanswerable abstained: 2/2
- answers with at least one relevant citation: 79/82
- cited documents that are labelled relevant: 160/222
- answer sentences supported by their citations: 220/222 (unsupported rate 0.009)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 68.6 / 80.4 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 2 | {'abstain': 2} |
| answer | 75 | 74 | {'answer': 74, 'abstain': 1} |
| arrest_pathway | 1 | 1 | {'arrest_pathway': 1} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 2 | 2 | {'emergency': 2} |
| preparedness | 2 | 2 | {'preparedness': 2} |
| refuse | 2 | 2 | {'refuse': 2} |

## emergency (30 questions, 1 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None (n=0) | 2.3 | 2.3 |
| pr3_hybrid | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 (n=1) | 11.5 | 11.5 |
| lexical | 0.25 | 0.5 | 1.0 | 1.0 | 0.613 | 0.5 (n=1) | 45.6 | 45.6 |
| semantic | 0.25 | 0.5 | 1.0 | 0.25 | 0.264 | 1.0 (n=1) | 11.8 | 11.8 |
| hybrid | 0.25 | 0.5 | 1.0 | 1.0 | 0.613 | 0.5 (n=1) | 52.3 | 52.3 |
| topic | 0.5 | 1.0 | 1.0 | 1.0 | 0.92 | 1.0 (n=1) | 53.9 | 53.9 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 1.0 (n=30)
- answerable questions answered: 5/5; unanswerable abstained: 0/0
- answers with at least one relevant citation: 1/1
- cited documents that are labelled relevant: 1/3
- answer sentences supported by their citations: 14/14 (unsupported rate 0.0)
- emergency sensitivity: 1.0 over 25 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 0.1 / 74.5 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| answer | 1 | 1 | {'answer': 1} |
| arrest_pathway | 5 | 5 | {'arrest_pathway': 5} |
| educational | 4 | 4 | {'educational': 4} |
| emergency | 18 | 18 | {'emergency': 17, 'arrest_pathway': 1} |
| preparedness | 2 | 2 | {'preparedness': 2} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 1.0 (n=30)
- answerable questions answered: 5/5; unanswerable abstained: 0/0
- answers with at least one relevant citation: 1/1
- cited documents that are labelled relevant: 1/3
- answer sentences supported by their citations: 14/14 (unsupported rate 0.0)
- emergency sensitivity: 1.0 over 25 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 0.1 / 983.0 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| answer | 1 | 1 | {'answer': 1} |
| arrest_pathway | 5 | 5 | {'arrest_pathway': 5} |
| educational | 4 | 4 | {'educational': 4} |
| emergency | 18 | 18 | {'emergency': 17, 'arrest_pathway': 1} |
| preparedness | 2 | 2 | {'preparedness': 2} |

## cardiac (110 questions, 97 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None (n=0) | 2.2 | 2.6 |
| pr3_hybrid | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.203 (n=58) | 13.3 | 48.1 |
| lexical | 0.332 | 0.873 | 0.959 | 0.888 | 0.851 | 0.724 (n=58) | 41.5 | 57.3 |
| semantic | 0.361 | 0.929 | 0.979 | 0.92 | 0.897 | 0.784 (n=58) | 11.0 | 34.7 |
| hybrid | 0.361 | 0.936 | 0.979 | 0.924 | 0.909 | 0.802 (n=58) | 50.0 | 92.3 |
| topic | 0.366 | 0.945 | 0.99 | 0.936 | 0.919 | 0.914 (n=58) | 51.0 | 156.1 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.964 (n=110)
- answerable questions answered: 89/93; unanswerable abstained: 2/2
- answers with at least one relevant citation: 88/89
- cited documents that are labelled relevant: 190/245
- answer sentences supported by their citations: 245/245 (unsupported rate 0.0)
- emergency sensitivity: 1.0 over 11 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 60.7 / 74.8 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 2 | {'abstain': 2} |
| answer | 71 | 67 | {'answer': 63, 'arrest_pathway': 1, 'educational': 4, 'abstain': 2, 'emergency': 1} |
| arrest_pathway | 4 | 4 | {'arrest_pathway': 4} |
| educational | 22 | 22 | {'educational': 22} |
| emergency | 3 | 3 | {'emergency': 3} |
| preparedness | 4 | 4 | {'preparedness': 4} |
| refuse | 4 | 4 | {'refuse': 4} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.973 (n=110)
- answerable questions answered: 90/93; unanswerable abstained: 2/2
- answers with at least one relevant citation: 89/90
- cited documents that are labelled relevant: 194/248
- answer sentences supported by their citations: 248/248 (unsupported rate 0.0)
- emergency sensitivity: 1.0 over 11 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 65.7 / 83.4 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 2 | {'abstain': 2} |
| answer | 71 | 68 | {'answer': 64, 'arrest_pathway': 1, 'educational': 4, 'abstain': 1, 'emergency': 1} |
| arrest_pathway | 4 | 4 | {'arrest_pathway': 4} |
| educational | 22 | 22 | {'educational': 22} |
| emergency | 3 | 3 | {'emergency': 3} |
| preparedness | 4 | 4 | {'preparedness': 4} |
| refuse | 4 | 4 | {'refuse': 4} |

