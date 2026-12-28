"""Build the pay table behind the report's pay check.

Reads the Stack Overflow Developer Survey public results for 2025 and 2026
and writes web/src/data/pay-table.json: for each country, the middle half
(25th to 75th percentile) of yearly pay for employed developers, in the
country's own currency, by years of professional experience.

The survey CSVs are large and stay out of the repo. Download them from
https://github.com/StackExchange/Survey/tree/main/packages/archive
(2025/results.csv and 2026/survey_results_public.csv), then run:

    uv run python scripts/build_pay_table.py <2025 results.csv> <2026 survey_results_public.csv>

The data is published under the Open Database License (ODbL 1.0), which
requires the attribution the table carries and the report shows.

Needs: the Stack Overflow survey CSVs, downloaded as described below.
"""

import csv
import json
import sys
from pathlib import Path
from statistics import quantiles

OUT = Path(__file__).resolve().parents[2] / "web/src/data/pay-table.json"

# A band below this many answers is too thin to show.
MIN_ANSWERS = 30

# Years of professional experience, inclusive. The last band is open-ended.
BANDS = [(0, 2), (3, 5), (6, 9), (10, 14), (15, 50)]

# ISO code -> (survey country name, local currency). Only countries with
# enough answers in their own currency. Left out on purpose: Turkey (see
# published_scales), Argentina (inflation makes two survey years disagree) and Ukraine (answers
# split between UAH and USD).
COUNTRIES = {
    "US": ("United States of America", "USD"),
    "DE": ("Germany", "EUR"),
    "GB": ("United Kingdom of Great Britain and Northern Ireland", "GBP"),
    "IN": ("India", "INR"),
    "FR": ("France", "EUR"),
    "CA": ("Canada", "CAD"),
    "NL": ("Netherlands", "EUR"),
    "AU": ("Australia", "AUD"),
    "IT": ("Italy", "EUR"),
    "BR": ("Brazil", "BRL"),
    "PL": ("Poland", "PLN"),
    "ES": ("Spain", "EUR"),
    "SE": ("Sweden", "SEK"),
    "CH": ("Switzerland", "CHF"),
    "AT": ("Austria", "EUR"),
    "CZ": ("Czech Republic", "CZK"),
    "PT": ("Portugal", "EUR"),
    "DK": ("Denmark", "DKK"),
    "NO": ("Norway", "NOK"),
    "BE": ("Belgium", "EUR"),
    "FI": ("Finland", "EUR"),
    "NZ": ("New Zealand", "NZD"),
    "ZA": ("South Africa", "ZAR"),
    "IL": ("Israel", "ILS"),
    "MX": ("Mexico", "MXN"),
    "GR": ("Greece", "EUR"),
    "HU": ("Hungary", "HUF"),
    "IE": ("Ireland", "EUR"),
    "RO": ("Romania", "RON"),
    "JP": ("Japan", "JPY"),
}

# Software roles only. The survey also covers students, researchers and
# managers, whose pay says nothing about a developer's.
_ROLES = {
    "AI/ML engineer",
    "Data engineer",
    "DevOps engineer or professional",
    "DevOps specialist",
    "Engineer, site reliability",
}

# (file argument index, role column, pay column) per survey year: the two
# years named the same questions differently.
_YEARS = [(1, "DevType", "CompTotal"), (2, "Role", "Compensation")]


def _is_developer(role: str) -> bool:
    return role.startswith("Developer") or role in _ROLES


def _answers(paths: list[str]) -> dict[str, dict[int, list[float]]]:
    """Yearly pay in local currency, by country code and band index."""
    by_name = {name: (code, cur) for code, (name, cur) in COUNTRIES.items()}
    pay: dict[str, dict[int, list[float]]] = {code: {} for code in COUNTRIES}
    csv.field_size_limit(10**8)
    for arg, role_col, pay_col in _YEARS:
        with open(paths[arg - 1], encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                country = by_name.get(row["Country"])
                if not country or row["Employment"] != "Employed":
                    continue
                code, currency = country
                if not row["Currency"].startswith(currency):
                    continue
                if not _is_developer(row[role_col]) or not row["WorkExp"].isdigit():
                    continue
                try:
                    amount = float(row[pay_col])
                except ValueError:
                    continue
                years = int(row["WorkExp"])
                band = next(
                    (i for i, (_, hi) in enumerate(BANDS) if years <= hi),
                    len(BANDS) - 1,
                )
                pay[code].setdefault(band, []).append(amount)
    return pay


def _middle_half(values: list[float]) -> list[int]:
    """25th, 50th and 75th percentile, rounded to the nearest thousand."""
    q1, median, q3 = quantiles(values, n=4)
    return [int(round(v, -3)) for v in (q1, median, q3)]


def _band_label(i: int) -> str:
    lo, hi = BANDS[i]
    return f"{lo}+" if i == len(BANDS) - 1 else f"{lo}-{hi}"


# Countries the survey can't cover, from a published pay scale instead.
# Turkey: ASELSAN's 2026 engineer scale (monthly pay, 16 salaries a year),
# supplied by the team on 2026-12-27. The scale is the middle of each band;
# the top quarter is set 20% above it for private companies, which pay more.
# An estimate, and the pay card says where it comes from.
TR_SOURCE = (
    "ASELSAN 2026 engineer pay scale, 16 salaries a year. "
    "Private companies assumed 20% higher"
)
_TR_MONTHLY = {
    "0-2": 85_400,
    "3-5": 97_900,
    "6-9": 126_500,
    "10-14": 159_000,
    "15+": 171_000,
}
SALARIES_A_YEAR = 16
PRIVATE_PREMIUM = 0.2


def published_scales() -> dict:
    bands = {}
    for band, monthly in _TR_MONTHLY.items():
        middle = monthly * SALARIES_A_YEAR
        bands[band] = {
            "range": [
                int(round(middle * 0.9, -3)),
                int(round(middle, -3)),
                int(round(middle * (1 + PRIVATE_PREMIUM), -3)),
            ],
            "answers": 0,
        }
    return {"TR": {"currency": "TRY", "bands": bands, "source": TR_SOURCE}}


def build(paths: list[str]) -> dict:
    countries = {}
    for code, bands in _answers(paths).items():
        currency = COUNTRIES[code][1]
        shown = {
            _band_label(i): {
                "range": _middle_half(v),
                "answers": len(v),
            }
            for i, v in sorted(bands.items())
            if len(v) >= MIN_ANSWERS
        }
        if shown:
            countries[code] = {"currency": currency, "bands": shown}
    return {
        "source": "Stack Overflow Developer Survey 2025 and 2026",
        "license": "ODbL 1.0",
        "countries": countries | published_scales(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    table = build(sys.argv[1:])
    OUT.write_text(json.dumps(table, indent=1) + "\n")
    print(f"wrote {OUT} ({len(table['countries'])} countries)")
