"""Facts about the job, kept only where the post's own text backs them:
pay, years, place, work mode, people to contact, and whether the latest
CV title fits.
"""

import re

from app.checks.profile import ALSO_ON_TARGET, roles_named
from app.match.models import JobContact, JobFacts, JobPlace, PostedPay, TitleCheck

_AMOUNT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([kK])?")


def _amounts(text: str) -> set[float]:
    """Every number in the text, with "70k" read as 70000."""
    found = set()
    for digits, k in _AMOUNT.findall(text):
        try:
            value = float(digits.replace(",", ""))
        except ValueError:
            continue
        found.add(value * 1000 if k else value)
    return found


def checked_pay(pay: PostedPay, jd_text: str) -> PostedPay | None:
    """The model's reading of the post's pay, only if both numbers are
    really in the post. A figure the post doesn't contain is never shown."""
    if not pay.stated or pay.low <= 0 or pay.high < pay.low:
        return None
    if len(pay.currency) != 3:
        return None
    amounts = _amounts(jd_text)
    # "70k" in the post read as 70: the post's own figure is 70000
    if pay.low not in amounts and pay.low * 1000 in amounts:
        pay = pay.model_copy(update={"low": pay.low * 1000, "high": pay.high * 1000})
    if pay.low not in amounts or pay.high not in amounts:
        return None
    return pay.model_copy(update={"currency": pay.currency.upper()})


# Years a title implies when the post states none: the low end of the
# survey's bands, so the pay range matches the level.
LEVEL_YEARS: dict[str, int] = {"junior": 1, "mid": 3, "senior": 6, "staff": 10}


MAX_CONTACTS = 3


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _states_years(years: int, jd_text: str) -> bool:
    return bool(re.search(rf"\b{years}\s*\+?\s*(?:years|yrs)", jd_text, re.IGNORECASE))


_HYBRID = re.compile(r"\bhybrid\b", re.I)


_REMOTE = re.compile(r"\b(fully |100% )?remote\b", re.I)


_NOT_REMOTE = re.compile(r"\b(not|no|non)[ -]remote\b", re.I)


_ON_SITE = re.compile(r"\b(on[- ]?site|in[- ]office|in the office)\b", re.I)


_OFFICE_DAYS = re.compile(r"\b([1-5])\s*(?:days?|x)\s*(?:a|per|/)\s*week\b", re.I)


def work_mode(jd_text: str) -> str | None:
    """Remote, hybrid or on-site, read from the post's own words by code.
    Hybrid wins: a hybrid post often also says "in office" or "remote"."""
    if _HYBRID.search(jd_text):
        days = _OFFICE_DAYS.search(jd_text)
        return f"Hybrid, {days.group(1)} days a week in office" if days else "Hybrid"
    if _REMOTE.search(jd_text) and not _NOT_REMOTE.search(jd_text):
        return "Remote"
    if _ON_SITE.search(jd_text):
        return "On-site"
    return None


_JUNIOR_TITLE = re.compile(r"\b(junior|jr|intern|graduate|trainee)\b", re.I)


def title_check(cv_title: str | None, job_title: str, level: str) -> TitleCheck | None:
    """Recruiter tools often filter on the latest title only. Flag the two
    misses that filter catches: a different kind of role (frontend title,
    backend job) and a junior title for a senior job. Generic titles name no
    kind of role and are never flagged."""
    if not cv_title or not job_title:
        return None
    job_roles = roles_named(job_title)
    on_target = set(job_roles)
    for role in job_roles:
        on_target |= ALSO_ON_TARGET.get(role, frozenset())
    cv_roles = roles_named(cv_title)
    if job_roles and cv_roles and not cv_roles & on_target:
        reason = "a different kind of role"
    elif level in ("senior", "staff") and _JUNIOR_TITLE.search(cv_title):
        reason = "a more junior title"
    else:
        return None
    return TitleCheck(cv_title=cv_title, job_title=job_title, reason=reason)


def job_facts(place: JobPlace, contacts: list[JobContact], jd_text: str) -> JobFacts:
    """The model's reading of the job, keeping only what the post really
    says: names and places must appear in it, years must be stated in it.
    Emails are found in the text by code, not by the model."""
    lowered = jd_text.lower()
    company = place.company.strip()
    title = " ".join(place.title.split())
    city = place.city.strip()
    code = place.country_code.strip().upper()
    if place.years_asked is not None and _states_years(place.years_asked, jd_text):
        years: int | None = place.years_asked
    else:
        years = LEVEL_YEARS.get(place.level)

    people: list[JobContact] = []
    for person in contacts:
        name = " ".join(person.name.split())
        # a full name, word for word from the post: a first name alone
        # can't be searched for, and a name not in the post is invented
        if len(name.split()) < 2 or len(name) > 60 or name not in jd_text:
            continue
        if any(p.name == name for p in people):
            continue
        people.append(JobContact(name=name, role=person.role.strip()[:40]))

    return JobFacts(
        company=company if company and company.lower() in lowered else None,
        country_code=code if re.fullmatch(r"[A-Z]{2}", code) else None,
        city=city if city and city.lower() in lowered else None,
        years=years,
        contacts=people[:MAX_CONTACTS],
        emails=list(dict.fromkeys(_EMAIL.findall(jd_text)))[:MAX_CONTACTS],
        title=title if title and title.lower() in lowered else None,
        level=place.level,
        work_mode=work_mode(jd_text),
    )
