# Market radar: cleaning of the raw posts

Script: `offline/market/clean.py`. Count after each step (posts from both channels).

| step | left | per year |
|---|---|---|
| raw posts | 11613 | 2018:451 2019:921 2020:1099 2021:2108 2022:3126 2023:1198 2024:1146 2025:935 2026:629 |
| not a vacancy dropped {'not_vacancy_tag': 2346, 'no_job_cue': 87, 'ad_course_event': 36} | 9144 | 2018:424 2019:909 2020:1093 2021:1880 2022:1973 2023:869 2024:856 2025:677 2026:463 |
| too short (<100 chars) dropped 6 | 9138 | 2018:419 2019:908 2020:1093 2021:1880 2022:1973 2023:869 2024:856 2025:677 2026:463 |
| duplicates and reposts dropped (exact 1063, near 925) | 7150 | 2018:360 2019:730 2020:877 2021:1478 2022:1393 2023:668 2024:661 2025:588 2026:395 |

- `@itmarket_uz` carries vacancies and resumes; its own hashtags (#vacancy, #резюме ...) decide. Resume posts and posts without a vacancy hashtag are dropped there.
- `@uzdev_jobs`: a post is dropped if it looks like a job seeker, a course/event/ad without any vacancy words, or has neither vacancy words nor hashtags.
- Duplicates: exact (hash of the normalised text without hashtags and contact placeholders, across both channels) and near (Jaccard > 0.8 of 5-word shingles, within one channel); the earliest post stays.
- Not checked by hand: the DESIGN_DOC asks for ~200 manually labelled posts to measure the vacancy filter (target 0.9). That still has to be done.
