# Market radar: role parser, three experiments

Script: `offline/market/role_models.py` (run by `run_pipeline.py`). Task: the profession of a vacancy post
(10 roles) from its text.

**Free labels.** The direction hashtags of `@uzdev_jobs` (`#frontend`, `#qa`, `#дизайнер` ...; list in `parse.HASHTAG_ROLE`).
Stack hashtags (`#php`, `#python`) are not labels: they are skills. A post is labelled only when its hashtags
name exactly one role. **Hashtags are cut out of the text** the models read. Labelled posts: 3306 of 7150 clean posts.

**Split by time** (DESIGN_DOC part III, 28): train = posts up to 2024 (2749), choose the model and
its regularisation on 2025 (324), final test on 2026 (233). Duplicates were removed before the split.

| model | macro-F1 2025 (val) | accuracy 2025 | macro-F1 2026 (test) | accuracy 2026 |
|---|---|---|---|---|
| a_keywords | 0.735 | 0.775 | 0.663 | 0.721 |
| b_tfidf_logreg(C=30) | 0.905 | 0.914 | 0.868 | 0.858 |
| c_numpy_mlp | 0.914 | 0.920 | 0.860 | 0.850 |

- a) keyword dictionary: regular expressions per role, the role with most distinct hits (`parse.ROLE_KEYWORDS`), no training.
- b) TF-IDF (words 1-2 + character 3-5-grams) + logistic regression, balanced class weights, C chosen on 2025.
- c) own neural network in numpy: the same TF-IDF -> 128 ReLU units -> softmax, Adam, L2, loss weighted
  by class frequency, the epoch is chosen on 2025.

Best on 2025 (the choosing year): **c_numpy_mlp**. The two trained models are within about one point of each other on 2026
(the test set has only 233 posts, so a gap of 0.01 is noise); both are far above the dictionary.

Per-role F1 of the best model on 2026 (dictionary for comparison):

| role | posts in test | F1 best | F1 dictionary |
|---|---|---|---|
| Backend | 39 | 0.89 | 0.80 |
| Frontend | 21 | 0.86 | 0.77 |
| Fullstack | 12 | 0.88 | 0.00 |
| Mobile | 14 | 0.84 | 0.68 |
| Data/ML | 39 | 0.72 | 0.75 |
| DevOps | 20 | 0.87 | 0.82 |
| QA | 21 | 0.83 | 0.58 |
| Design | 19 | 0.95 | 0.82 |
| PM/BA | 7 | 0.92 | 0.82 |
| Other | 41 | 0.84 | 0.58 |

**What is used for the final roles.** A post whose hashtags name exactly one role gets that role (it is the
channel's own label: 3306 posts). All other posts (3844, including all of `@itmarket_uz`,
which has no direction hashtags) get the best model's prediction. The model was fitted on posts up to 2024 and is not refitted.

Final distribution of roles over all clean posts: {'Backend': 1659, 'Other': 1337, 'Frontend': 962, 'Mobile': 952, 'PM/BA': 478, 'Design': 445, 'DevOps': 435, 'Fullstack': 369, 'QA': 365, 'Data/ML': 148}.

**Level and format rules** (regular expressions, `parse.py`), checked against hashtags with the tag cut out:
level equals the single level hashtag in 324 of 400 posts (81.0%);
posts tagged `#remote` are read as remote/hybrid in 148 of 189 (78.3%).

**Caveats.** (1) The test set is posts that carry a direction hashtag: the channel's tagged posts are probably
easier than untagged ones and all of `@itmarket_uz` is unlabelled, so the true accuracy on all posts is likely lower.
(2) Hashtags are partly noisy labels (a post can be tagged `#frontend` and `#backend`; those are left out).
(3) The ~200 hand-labelled posts from the DESIGN_DOC are not done yet.
