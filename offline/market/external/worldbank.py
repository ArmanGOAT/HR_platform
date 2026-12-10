"""World Bank API v2, Uzbekistan, yearly. Missing recent years: the last value is carried forward (flagged in the series name
by the report, see market_external.carried)."""
from common import cached, get_json

INDICATORS = {"gdp_growth": "NY.GDP.MKTP.KD.ZG", "ict_exports": "BX.GSR.CCIS.CD",
              "internet_users": "IT.NET.USER.ZS", "pop_15_64": "SP.POP.1564.TO"}
LAST_YEAR = 2026


def fetch():
    return {name: get_json(f"https://api.worldbank.org/v2/country/UZB/indicator/{code}", format="json",
                           per_page=100, date="2015:2026")[1] for name, code in INDICATORS.items()}


def rows():
    out, carried = [], {}
    for name, items in cached("world_bank", fetch).items():
        values = {int(i["date"]): i["value"] for i in items or [] if i["value"] is not None}
        last = max(values)
        for y in range(2015, LAST_YEAR + 1):
            if y in values:
                v = values[y]
            elif y > last:
                v = values[last]
                carried.setdefault(name, []).append(y)
            else:
                continue
            out.append(("world_bank", name, str(y), v))
    return out, carried
