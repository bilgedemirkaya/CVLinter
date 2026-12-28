"""US states, and finding one in a written place ("Austin, TX", "Texas").

The pay check scales US pay by state, so it needs the state a CV or a job
post names. Only called for places already known to be in the US.
"""

import re

US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut",
    "DE": "Delaware", "DC": "Washington, D.C.", "FL": "Florida",
    "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky",
    "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire",
    "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming",
}  # fmt: skip

# "Washington, DC" names the capital, not the state, so it's tried first
_DC = re.compile(r"\bwashington,?\s*d\.?\s?c\b|\bd\.c\.", re.IGNORECASE)
# a code only counts as a state after a comma or before a ZIP code:
# "Austin, TX" or "TX 78701", never a word like "IN" or "OR" in a sentence
_CODE = re.compile(r",\s*([A-Z]{2})\b|\b([A-Z]{2})\s+\d{5}\b")
# longest names first, so "West Virginia" wins over "Virginia"
_NAME = re.compile(
    r"\b("
    + "|".join(
        re.escape(name)
        for name in sorted(US_STATES.values(), key=len, reverse=True)
        if name != US_STATES["DC"]
    )
    + r")\b",
    re.IGNORECASE,
)
_BY_NAME = {name.lower(): code for code, name in US_STATES.items()}


def us_state(place: str | None) -> str | None:
    """The two-letter code of the state a place names, if it names one."""
    if not place:
        return None
    if place.strip() in US_STATES:  # a bare code, as a parser's state field
        return place.strip()
    if _DC.search(place):
        return "DC"
    for match in _CODE.finditer(place):
        code = match.group(1) or match.group(2)
        if code in US_STATES:
            return code
    found = _NAME.search(place)
    return _BY_NAME[found.group(1).lower()] if found else None
