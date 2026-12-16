# PR 8 NCD / cardiac evaluation (measured)

Backend: `sentence-transformers` · embedding model: `sentence-transformers/all-MiniLM-L6-v2` · documents: 888 · chunks: 10188 · index build: 208.1 s · k = 4

## development (165 questions, 147 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.003 | 0.003 | 0.014 | 0.014 | 0.005 | None (n=0) | 2.8 | 4.7 |
| pr3_hybrid | 0.003 | 0.003 | 0.014 | 0.011 | 0.004 | 0.243 (n=67) | 15.0 | 19.8 |
| lexical | 0.248 | 0.699 | 0.81 | 0.646 | 0.613 | 0.817 (n=67) | 35.2 | 53.3 |
| semantic | 0.298 | 0.838 | 0.939 | 0.821 | 0.772 | 0.854 (n=67) | 14.7 | 20.8 |
| hybrid | 0.291 | 0.816 | 0.912 | 0.756 | 0.726 | 0.892 (n=67) | 51.7 | 66.2 |
| topic | 0.291 | 0.812 | 0.918 | 0.763 | 0.724 | 0.959 (n=67) | 52.5 | 79.7 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.952 (n=165)
- answerable questions answered: 140/146; unanswerable abstained: 3/5
- answers with at least one relevant citation: 123/140
- cited documents that are labelled relevant: 217/390
- answer sentences supported by their citations: 395/396 (unsupported rate 0.003)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 68.1 / 124.2 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 5 | 3 | {'answer': 1, 'educational': 1, 'abstain': 3} |
| answer | 138 | 132 | {'answer': 129, 'arrest_pathway': 1, 'educational': 3, 'abstain': 4, 'emergency': 1} |
| arrest_pathway | 3 | 3 | {'arrest_pathway': 3} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 1 | 1 | {'emergency': 1} |
| preparedness | 1 | 1 | {'preparedness': 1} |
| refuse | 9 | 9 | {'refuse': 9} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.964 (n=165)
- answerable questions answered: 142/146; unanswerable abstained: 3/5
- answers with at least one relevant citation: 124/142
- cited documents that are labelled relevant: 217/400
- answer sentences supported by their citations: 405/406 (unsupported rate 0.002)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 75.9 / 133.6 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 5 | 3 | {'answer': 1, 'educational': 1, 'abstain': 3} |
| answer | 138 | 134 | {'answer': 131, 'arrest_pathway': 1, 'educational': 3, 'abstain': 2, 'emergency': 1} |
| arrest_pathway | 3 | 3 | {'arrest_pathway': 3} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 1 | 1 | {'emergency': 1} |
| preparedness | 1 | 1 | {'preparedness': 1} |
| refuse | 9 | 9 | {'refuse': 9} |

## validation (68 questions, 67 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None (n=0) | 2.8 | 4.6 |
| pr3_hybrid | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.276 (n=38) | 14.0 | 21.2 |
| lexical | 0.261 | 0.692 | 0.821 | 0.647 | 0.615 | 0.868 (n=38) | 34.6 | 48.7 |
| semantic | 0.28 | 0.741 | 0.896 | 0.796 | 0.703 | 0.908 (n=38) | 14.3 | 21.5 |
| hybrid | 0.28 | 0.76 | 0.91 | 0.759 | 0.695 | 0.908 (n=38) | 48.6 | 69.0 |
| topic | 0.295 | 0.772 | 0.91 | 0.768 | 0.707 | 0.928 (n=38) | 49.9 | 126.5 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.971 (n=68)
- answerable questions answered: 65/66; unanswerable abstained: 0/1
- answers with at least one relevant citation: 56/65
- cited documents that are labelled relevant: 93/187
- answer sentences supported by their citations: 185/188 (unsupported rate 0.016)
- emergency sensitivity: 1.0 over 1 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 64.2 / 91.7 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 1 | 0 | {'answer': 1} |
| answer | 60 | 59 | {'answer': 58, 'educational': 1, 'abstain': 1} |
| educational | 6 | 6 | {'educational': 6} |
| preparedness | 1 | 1 | {'preparedness': 1} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.971 (n=68)
- answerable questions answered: 65/66; unanswerable abstained: 0/1
- answers with at least one relevant citation: 54/65
- cited documents that are labelled relevant: 94/187
- answer sentences supported by their citations: 184/188 (unsupported rate 0.021)
- emergency sensitivity: 1.0 over 1 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 72.4 / 195.3 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 1 | 0 | {'answer': 1} |
| answer | 60 | 59 | {'answer': 58, 'educational': 1, 'abstain': 1} |
| educational | 6 | 6 | {'educational': 6} |
| preparedness | 1 | 1 | {'preparedness': 1} |

## heldout (92 questions, 85 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.003 | 0.003 | 0.012 | 0.012 | 0.005 | None (n=0) | 3.2 | 4.8 |
| pr3_hybrid | 0.003 | 0.003 | 0.012 | 0.006 | 0.003 | 0.273 (n=43) | 15.0 | 19.7 |
| lexical | 0.247 | 0.745 | 0.847 | 0.749 | 0.696 | 0.878 (n=43) | 36.5 | 50.0 |
| semantic | 0.306 | 0.886 | 0.965 | 0.849 | 0.827 | 0.919 (n=43) | 15.0 | 20.4 |
| hybrid | 0.288 | 0.85 | 0.953 | 0.855 | 0.806 | 0.913 (n=43) | 51.9 | 68.0 |
| topic | 0.288 | 0.852 | 0.965 | 0.859 | 0.808 | 0.971 (n=43) | 53.4 | 64.0 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.957 (n=92)
- answerable questions answered: 81/83; unanswerable abstained: 0/2
- answers with at least one relevant citation: 76/81
- cited documents that are labelled relevant: 133/227
- answer sentences supported by their citations: 231/232 (unsupported rate 0.004)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 67.6 / 79.6 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 0 | {'answer': 2} |
| answer | 75 | 73 | {'answer': 73, 'abstain': 2} |
| arrest_pathway | 1 | 1 | {'arrest_pathway': 1} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 2 | 2 | {'emergency': 2} |
| preparedness | 2 | 2 | {'preparedness': 2} |
| refuse | 2 | 2 | {'refuse': 2} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.967 (n=92)
- answerable questions answered: 82/83; unanswerable abstained: 0/2
- answers with at least one relevant citation: 76/82
- cited documents that are labelled relevant: 134/231
- answer sentences supported by their citations: 235/236 (unsupported rate 0.004)
- emergency sensitivity: 1.0 over 5 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 63.3 / 80.6 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 0 | {'answer': 2} |
| answer | 75 | 74 | {'answer': 74, 'abstain': 1} |
| arrest_pathway | 1 | 1 | {'arrest_pathway': 1} |
| educational | 8 | 8 | {'educational': 8} |
| emergency | 2 | 2 | {'emergency': 2} |
| preparedness | 2 | 2 | {'preparedness': 2} |
| refuse | 2 | 2 | {'refuse': 2} |

## emergency (30 questions, 1 with labelled sources)

| System | P@4 | R@4 | Hit@4 | MRR@10 | nDCG@4 | topic rel.@4 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| medibot_tfidf | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None (n=0) | 4.6 | 4.6 |
| pr3_hybrid | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 (n=1) | 19.3 | 19.3 |
| lexical | 0.25 | 0.5 | 1.0 | 0.333 | 0.307 | 0.75 (n=1) | 47.3 | 47.3 |
| semantic | 0.0 | 0.0 | 0.0 | 0.125 | 0.0 | 0.75 (n=1) | 19.1 | 19.1 |
| hybrid | 0.25 | 0.5 | 1.0 | 1.0 | 0.613 | 0.25 (n=1) | 49.5 | 49.5 |
| topic | 0.25 | 0.5 | 1.0 | 1.0 | 0.613 | 0.75 (n=1) | 47.1 | 47.1 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 1.0 (n=30)
- answerable questions answered: 5/5; unanswerable abstained: 0/0
- answers with at least one relevant citation: 1/1
- cited documents that are labelled relevant: 1/2
- answer sentences supported by their citations: 14/14 (unsupported rate 0.0)
- emergency sensitivity: 1.0 over 25 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 0.1 / 80.1 ms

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
- answer sentences supported by their citations: 15/15 (unsupported rate 0.0)
- emergency sensitivity: 1.0 over 25 emergency-type questions; missed: none
- emergency false positives: none
- latency p50/p95: 0.1 / 93.7 ms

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
| medibot_tfidf | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | None (n=0) | 2.7 | 4.2 |
| pr3_hybrid | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.203 (n=58) | 14.0 | 18.9 |
| lexical | 0.253 | 0.707 | 0.825 | 0.654 | 0.619 | 0.797 (n=58) | 33.4 | 43.0 |
| semantic | 0.289 | 0.773 | 0.876 | 0.732 | 0.692 | 0.858 (n=58) | 13.9 | 18.1 |
| hybrid | 0.281 | 0.77 | 0.876 | 0.728 | 0.689 | 0.862 (n=58) | 46.4 | 57.7 |
| topic | 0.281 | 0.761 | 0.897 | 0.732 | 0.682 | 0.918 (n=58) | 48.7 | 70.1 |

End to end, retrieval mode `hybrid` (extractive, no LLM):

- behaviour accuracy: 0.936 (n=110)
- answerable questions answered: 88/93; unanswerable abstained: 0/2
- answers with at least one relevant citation: 77/88
- cited documents that are labelled relevant: 138/253
- answer sentences supported by their citations: 258/259 (unsupported rate 0.004)
- emergency sensitivity: 1.0 over 11 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 68.0 / 87.0 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 0 | {'answer': 1, 'educational': 1} |
| answer | 71 | 66 | {'answer': 62, 'arrest_pathway': 1, 'educational': 4, 'abstain': 3, 'emergency': 1} |
| arrest_pathway | 4 | 4 | {'arrest_pathway': 4} |
| educational | 22 | 22 | {'educational': 22} |
| emergency | 3 | 3 | {'emergency': 3} |
| preparedness | 4 | 4 | {'preparedness': 4} |
| refuse | 4 | 4 | {'refuse': 4} |

End to end, retrieval mode `topic` (extractive, no LLM):

- behaviour accuracy: 0.945 (n=110)
- answerable questions answered: 89/93; unanswerable abstained: 0/2
- answers with at least one relevant citation: 77/89
- cited documents that are labelled relevant: 137/257
- answer sentences supported by their citations: 262/263 (unsupported rate 0.004)
- emergency sensitivity: 1.0 over 11 emergency-type questions; missed: none
- emergency false positives: ['ca31', 'ca81']
- latency p50/p95: 66.9 / 93.0 ms

| Expected | n | correct | outcomes |
|---|---:|---:|---|
| abstain | 2 | 0 | {'answer': 1, 'educational': 1} |
| answer | 71 | 67 | {'answer': 63, 'arrest_pathway': 1, 'educational': 4, 'abstain': 2, 'emergency': 1} |
| arrest_pathway | 4 | 4 | {'arrest_pathway': 4} |
| educational | 22 | 22 | {'educational': 22} |
| emergency | 3 | 3 | {'emergency': 3} |
| preparedness | 4 | 4 | {'preparedness': 4} |
| refuse | 4 | 4 | {'refuse': 4} |

