"""GitHub search API (anonymous, 10 requests/min): users with location:Uzbekistan, by main language, cumulative count of
accounts created before January 1 of a year -> developer-supply proxy. Row for year Y = accounts created before Y+1-01-01."""
import time

from common import cached, get_json

LANGS = ["Python", "JavaScript", "TypeScript", "Java", "PHP", "C#", "Go", "Kotlin", "Swift", "Dart"]
YEARS = range(2018, 2026)       # end of 2018 .. end of 2025; 2026 is partial, so it is left out


def total(lang, year):
    q = f"location:Uzbekistan created:<{year + 1}-01-01" + (f" language:{lang}" if lang else "")
    time.sleep(6.5)
    return get_json("https://api.github.com/search/users", q=q, per_page=1)["total_count"]


def fetch():
    return {lang or "all": {str(y): total(lang, y) for y in YEARS} for lang in [None] + LANGS}


def rows():
    return [("github", f"gh_users:{lang}", y, n) for lang, by_year in cached("github", fetch).items()
            for y, n in by_year.items()]
