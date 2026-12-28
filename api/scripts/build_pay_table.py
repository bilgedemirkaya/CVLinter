"""Build the pay table behind the report's pay check.

Reads the Stack Overflow Developer Survey public results for 2025 and 2026
and writes web/src/data/pay-table.json: for each country, the middle half
(25th to 75th percentile) of yearly pay for employed developers, in the
country's own currency, by years of professional experience.

A band with too few answers of its own is estimated from the nearest band
that has enough (or the country's pay across all years when none has),
scaled by how pay grows with experience in the countries that have answers
for every band. The US also gets one factor per state,
from the Bureau of Labor Statistics (software developers' median pay in the
state over the national median). BLS data is public domain; the script
fetches it from the BLS public API, so it needs network access.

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
import urllib.request
from pathlib import Path
from statistics import median, quantiles

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.us_states import US_STATES

OUT = Path(__file__).resolve().parents[2] / "web/src/data/pay-table.json"

# A band below this many answers of its own is estimated instead.
MIN_ANSWERS = 30
# A country below this many answers in all is left out, and so is one
# where no band has MIN_ANSWERS of its own (every number would be scaled).
MIN_COUNTRY = 40
# Some people give monthly pay where the survey asks for yearly, which reads
# as a twelfth of a salary. Answers further than this factor from the
# country's median are dropped as mistyped.
PLAUSIBLE = 6

# Years of professional experience, inclusive. The last band is open-ended.
BANDS = [(0, 2), (3, 5), (6, 9), (10, 14), (15, 50)]

# ISO code -> (survey country name, currency). Left out on purpose: Turkey
# (too few answers; see published_scales) and Iran (rates too unstable to
# compare answers). Argentina and Ukraine are in USD: answers there are
# split between USD and a currency that moved a lot between the two survey
# years, so the survey's own USD conversion is the steadier number.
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
    "UA": ("Ukraine", "USD"),
    "AR": ("Argentina", "USD"),
    "BG": ("Bulgaria", "EUR"),
    "RU": ("Russian Federation", "RUB"),
    "PK": ("Pakistan", "PKR"),
    "CN": ("China", "CNY"),
    "CO": ("Colombia", "COP"),
    "BD": ("Bangladesh", "BDT"),
    "RS": ("Serbia", "EUR"),
    "SK": ("Slovakia", "EUR"),
    "ID": ("Indonesia", "IDR"),
    "NG": ("Nigeria", "NGN"),
    "CL": ("Chile", "CLP"),
    "LT": ("Lithuania", "EUR"),
    "HR": ("Croatia", "EUR"),
    "PH": ("Philippines", "PHP"),
    "EG": ("Egypt", "EGP"),
    "TW": ("Taiwan", "TWD"),
    "LV": ("Latvia", "EUR"),
    "EE": ("Estonia", "EUR"),
    "SI": ("Slovenia", "EUR"),
    "SG": ("Singapore", "SGD"),
    "LK": ("Sri Lanka", "LKR"),
    "VN": ("Viet Nam", "VND"),
    "MY": ("Malaysia", "MYR"),
}

# Answers in an older currency, converted at the fixed rate it was replaced
# at: Bulgaria joined the euro on 1 January 2026 at 1.95583 lev.
FIXED_RATES = {"BGN": ("EUR", 1 / 1.95583)}
# Serbia: many developers are paid in euros. Dinars are converted at the
# National Bank of Serbia's managed rate, about 117 a euro in both survey
# years.
FIXED_RATES["RSD"] = ("EUR", 1 / 117)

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


def _amount(row: dict[str, str], pay_col: str, currency: str) -> float | None:
    """The answer's yearly pay in the country's table currency, if it can
    be put in it."""
    answered = row["Currency"][:3]
    try:
        if currency == "USD" and answered != "USD":
            return float(row["ConvertedCompYearly"])
        amount = float(row[pay_col])
    except ValueError:
        return None
    if answered == currency:
        return amount
    target, rate = FIXED_RATES.get(answered, (None, 0.0))
    return amount * rate if target == currency else None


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
                if not _is_developer(row[role_col]) or not row["WorkExp"].isdigit():
                    continue
                amount = _amount(row, pay_col, currency)
                if amount is None:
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


def plausible(bands: dict[int, list[float]]) -> dict[int, list[float]]:
    """The answers without the ones too far from the country's median to be
    a yearly salary (see PLAUSIBLE)."""
    middle = median(v for values in bands.values() for v in values)
    low, high = middle / PLAUSIBLE, middle * PLAUSIBLE
    kept = {i: [v for v in values if low <= v <= high] for i, values in bands.items()}
    return {i: values for i, values in kept.items() if values}


def experience_curve(answers: dict[str, dict[int, list[float]]]) -> list[float]:
    """Each band's median pay over the country's all-years median, the
    median of that ratio across the countries with answers for every band."""
    ratios: list[list[float]] = [[] for _ in BANDS]
    for bands in answers.values():
        if not all(len(bands.get(i, [])) >= MIN_ANSWERS for i in range(len(BANDS))):
            continue
        overall = median(v for values in bands.values() for v in values)
        for i in range(len(BANDS)):
            ratios[i].append(median(bands[i]) / overall)
    return [round(median(r), 2) for r in ratios]


def _country_bands(bands: dict[int, list[float]], curve: list[float]) -> dict:
    """Each band's middle half: measured when the band has enough answers
    of its own, else scaled along the curve from the nearest measured band
    (so an estimate never undercuts a measured band below it), or from all
    the country's answers when no band has enough."""
    everyone = [v for values in bands.values() for v in values]
    measured = {i: _middle_half(v) for i, v in bands.items() if len(v) >= MIN_ANSWERS}
    shown = {}
    for i in range(len(BANDS)):
        if i in measured:
            shown[_band_label(i)] = {"range": measured[i], "answers": len(bands[i])}
            continue
        if measured:
            near = min(measured, key=lambda k: (abs(k - i), k))
            base, scale = measured[near], curve[i] / curve[near]
            answers = len(bands[near])
        else:
            base, scale, answers = _middle_half(everyone), curve[i], len(everyone)
        shown[_band_label(i)] = {
            "range": [int(round(v * scale, -3)) for v in base],
            "answers": answers,
            "estimated": True,
        }
    return shown


# US states: BLS Occupational Employment and Wage Statistics, software
# developers (SOC 15-1252), annual median wage. Series IDs per
# https://www.bls.gov/help/hlpforma.htm#OE
BLS_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08",
    "CT": "09", "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15",
    "ID": "16", "IL": "17", "IN": "18", "IA": "19", "KS": "20", "KY": "21",
    "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27",
    "MS": "28", "MO": "29", "MT": "30", "NE": "31", "NV": "32", "NH": "33",
    "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53",
    "WV": "54", "WI": "55", "WY": "56",
}  # fmt: skip


def _bls_series(area: str) -> str:
    # survey, area type + code, all industries, occupation, annual median
    return f"OEU{area}000000151252" + "13"


def us_state_factors() -> tuple[str, dict[str, dict]]:
    """Per state, its name and its developers' median pay over the national
    median. A state BLS publishes no figure for is left out."""
    ids = {"US": _bls_series("N0000000")} | {
        state: _bls_series(f"S{fips}00000") for state, fips in STATE_FIPS.items()
    }
    medians: dict[str, tuple[str, int]] = {}
    items = list(ids.items())
    for start in range(0, len(items), 25):  # the keyless API takes 25 a call
        chunk = dict(items[start : start + 25])
        request = urllib.request.Request(
            BLS_URL,
            data=json.dumps({"seriesid": list(chunk.values())}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            series = json.load(response)["Results"]["series"]
        by_id = {v: k for k, v in chunk.items()}
        for s in series:
            latest = s["data"][0] if s["data"] else None
            if latest and latest["value"].isdigit():
                medians[by_id[s["seriesID"]]] = (latest["year"], int(latest["value"]))
    year, national = medians.pop("US")
    factors = {
        state: {"name": US_STATES[state], "factor": round(pay / national, 2)}
        for state, (_, pay) in sorted(medians.items())
    }
    return f"BLS wage statistics, May {year}", factors


def build(paths: list[str]) -> dict:
    answers = {
        code: plausible(bands) for code, bands in _answers(paths).items() if bands
    }
    curve = experience_curve(answers)
    countries = {}
    for code, bands in answers.items():
        if sum(len(v) for v in bands.values()) < MIN_COUNTRY:
            continue
        shown = _country_bands(bands, curve)
        # every band scaled, none measured: too thin to show at all
        if all(band.get("estimated") for band in shown.values()):
            continue
        countries[code] = {"currency": COUNTRIES[code][1], "bands": shown}
    state_source, factors = us_state_factors()
    countries["US"]["states"] = factors
    countries["US"]["state_source"] = state_source
    return {
        "source": "Stack Overflow Developer Survey 2025 and 2026",
        "license": "ODbL 1.0",
        "curve": {_band_label(i): ratio for i, ratio in enumerate(curve)},
        "countries": countries | published_scales(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    table = build(sys.argv[1:])
    OUT.write_text(json.dumps(table, indent=1) + "\n")
    print(f"wrote {OUT} ({len(table['countries'])} countries)")
