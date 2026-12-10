"""Central Bank of Uzbekistan: USD/UZS on the 15th of each month -> yearly average."""
import collections
import datetime
import time

from common import cached, get_json


def fetch():
    out, today = {}, datetime.date.today()
    for y in range(2018, today.year + 1):
        for m in range(1, 13):
            day = datetime.date(y, m, 15)
            if datetime.date(y, 7, 1) > day and y == 2018 or day > today:
                continue
            try:
                out[str(day)] = float(get_json(f"https://cbu.uz/ru/arkhiv-kursov-valyut/json/USD/{day}/")[0]["Rate"])
            except Exception:
                out[str(day)] = None       # a gap: the month is skipped in the average
            time.sleep(0.2)
    return out


def rows():
    years = collections.defaultdict(list)
    for day, rate in cached("cbu", fetch).items():
        if rate:
            years[day[:4]].append(rate)
    return [("cbu", "usd_uzs", y, round(sum(v) / len(v), 1)) for y, v in sorted(years.items())]
