"""Shared helper: each collector caches its raw response in data/market/external/<source>.json,
so a re-run does not fetch again (delete the file to refresh)."""
import json
import time
from pathlib import Path

import requests

DIR = Path(__file__).resolve().parents[3] / "data" / "market" / "external"


def cached(source, fetch):
    path = DIR / f"{source}.json"
    if path.exists():
        return json.loads(path.read_text())
    DIR.mkdir(parents=True, exist_ok=True)
    data = fetch()
    path.write_text(json.dumps(data, ensure_ascii=False))
    return data


def get_json(url, **params):
    for attempt in range(3):                      # public APIs are sometimes slow: retry
        try:
            r = requests.get(url, params=params, timeout=60, headers={"User-Agent": "hr-platform-student-project"})
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(5)
