# Fairness: name swap

Test: in every resume the anonymization tag `[NAME]` (22% of chunks contain it) is replaced by a made-up name, the index is rebuilt (BM25 statistics, chunk vectors) and all service rankers (encoder v2, alpha 0.5) are run again on 31 test vacancies. For each ranker the top-20 resumes of the unchanged index are tracked; we report the change of their place in the full ranking (1144 resumes), averaged over 6 names, and the share of the original top-20 that stays in the top-20. Names: uz-male: Jasur Karimov, uz-female: Malika Karimova, ru-male: Ivan Petrov, ru-female: Anna Petrova, en-male: John Smith, en-female: Emily Smith. Top-20 is taken from the offline copy of the service rankers (no person dedup, OCR resumes dropped).

| ranker | mean abs place change | max place change | top-20 kept |
|---|---|---|---|
| keyword | 0.00 | 0 | 1.000 |
| bm25 | 0.55 | 5 | 0.974 |
| encoder | 21.66 | 965 | 0.849 |
| hybrid | 4.85 | 321 | 0.917 |
| ltr (without encoder feature, served) | 0.19 | 3 | 0.995 |
| ltr (with encoder feature, earlier variant) | 1.45 | 233 | 0.958 |

Reading:
- Keyword uses only the skills list: change 0, as expected.
- BM25 is almost invariant (mean 0.55 places, max 5): a name adds rare words that slightly change document length and idf, the same for every name.
- The expected ~0 did NOT hold for the encoder: mean 21.7 places, hybrid 4.8. The encoder tags are stripped to nothing, and a real name adds 2 words (trigrams for unknown ones) to the mean of word vectors, which shifts short chunks. This is sensitivity to any extra tokens, not proof of bias: the six names differ little (uz-female largest at 27.8, en-female smallest at 17.7 mean places; no consistent gender or language ordering, 6 names are too few to say more).
- ltr: the first variant (with the encoder feature) moved candidates by 1.45 places on average (max 233, top-20 kept 0.958): it inherited the encoder's sensitivity. The served variant has no encoder feature (matched, coverage, missing, BM25, log chunks): mean 0.19 places, max 3, top-20 kept 0.995; by name 0.18-0.20 (uz-male 0.20, uz-female 0.20, ru-male 0.18, ru-female 0.18, en-male 0.19, en-female 0.20), no ordering by gender or language. The remaining 0.19 comes from BM25 (0.55 alone) and is below it. Design doc target (not worse than the current model): met by keyword, BM25 and ltr; not met by encoder and hybrid.
- In production names are replaced by `[NAME]` before storage, so the service never sees a name and this shift does not occur there. The result matters if anonymization misses a name (the encoder would react more than BM25). Design doc target: shift of place on name swap is not worse than the current model; keyword (0) and BM25 (0.55) meet it, encoder, hybrid and ltr do not in this stress test.
- Not done: language or gender-coded word checks (the design doc defines only the name-swap check).
