"""Run all collectors (cached) and return the rows for the market_external table."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cbu, github, stackexchange, weather, worldbank


def collect():
    wb_rows, carried = worldbank.rows()
    rows = weather.rows() + wb_rows + cbu.rows() + stackexchange.rows() + github.rows()
    return rows, carried


if __name__ == "__main__":
    rows, carried = collect()
    print(len(rows), "rows; carried forward:", carried)
