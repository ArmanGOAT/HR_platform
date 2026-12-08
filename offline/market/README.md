# Market radar: Telegram collector

Downloads the text of posts from the public IT-vacancy channels `uzdev_jobs` and
`itmarket_uz`, removes recruiter contacts and saves the posts as JSONL.

## Run

From the repo root, with `TG_API_ID` / `TG_API_HASH` in `.env` and the existing
`session.session` in the root (no new login):

    pip install -r offline/market/requirements.txt
    python offline/market/collect_telegram.py                 # both channels
    python offline/market/collect_telegram.py --limit 50      # quick test run
    python offline/market/collect_telegram.py --channels uzdev_jobs --out data/market/raw

Output: `data/market/raw/<channel>.jsonl` (git-ignored). One post per line:
`channel`, `id`, `date` (UTC), `text`, `hashtags`, `has_media`, `forwarded`,
`collected_at`, `collector_version`. Hashtags stay in `text` and are also copied
to `hashtags`.

Runs are incremental: the next run fetches only posts newer than the largest `id`
in the file, so an interrupted run (Ctrl+C) can simply be started again.

## Privacy

- Contacts (e-mails, phones, `@usernames`, t.me links, other links, and contacts
  hidden behind text links or mentions) are replaced with `[EMAIL]`, `[PHONE]`,
  `[CONTACT]`, `[LINK]` before anything is written. The original text is never stored.
- The collector never prints post text or any contact value, only counts.
- Do not commit `.env`, `session.session` or anything under `data/`.

## Tests

    python3 -m unittest discover -s offline/market/tests -v
