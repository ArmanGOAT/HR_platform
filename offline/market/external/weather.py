"""Open-Meteo archive: daily mean temperature in Tashkent -> monthly mean. Rows: (source, series, period, value)."""
import collections
import datetime

from common import cached, get_json


def fetch():
    end = datetime.date.today() - datetime.timedelta(days=7)      # the archive lags a few days
    return get_json("https://archive-api.open-meteo.com/v1/archive", latitude=41.31, longitude=69.28,
                    start_date="2018-07-01", end_date=str(end), daily="temperature_2m_mean", timezone="Asia/Tashkent")


def rows():
    d = cached("open_meteo", fetch)["daily"]
    months = collections.defaultdict(list)
    for day, t in zip(d["time"], d["temperature_2m_mean"]):
        if t is not None:
            months[day[:7]].append(t)
    return [("open_meteo", "temp_tashkent", m, round(sum(v) / len(v), 2)) for m, v in sorted(months.items())]
