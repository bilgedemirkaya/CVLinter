"""Does this CV look like a software engineer's?

Cvlinter's checks, pay table and job match are built for software
engineers (CLAUDE.md principle 3). A nurse's or an accountant's CV still
gets a report, but the report says up front that it may be off. This is a
plain word check, no AI: a software title, a computing degree, a summary
that names the work, or a handful of programming skills is enough. When
nothing at all was read, it makes no claim, because that's a reading
problem, not a field one.
"""

import re

from app.models import ParseResponse

_TITLE = re.compile(
    r"\b(developer|programmer|software|swe|sde|devops|sre|full[- ]?stack|"
    r"front[- ]?end|back[- ]?end|cto|engineering manager|tech(nical)? lead)\b"
    r"|\b(data|ml|machine learning|ai|cloud|platform|site reliability|mobile|"
    r"ios|android|web|security|qa|test|automation|embedded|firmware|game|"
    r"systems?|infrastructure|solutions?|application)\s+"
    r"(engineer|developer|architect|scientist)s?\b",
    re.IGNORECASE,
)

_DEGREE = re.compile(
    r"\b(computer science|computer engineering|software|informatics|"
    r"information technology|data science|artificial intelligence|computing)\b",
    re.IGNORECASE,
)

# Skills common enough on engineers' CVs that four of them settle it.
_TECH_SKILLS = frozenset(
    [
        "python",
        "java",
        "javascript",
        "typescript",
        "go",
        "golang",
        "rust",
        "c++",
        "c#",
        "ruby",
        "php",
        "kotlin",
        "swift",
        "scala",
        "sql",
        "postgresql",
        "postgres",
        "mysql",
        "mongodb",
        "redis",
        "react",
        "angular",
        "vue",
        "vue.js",
        "next.js",
        "node.js",
        "nodejs",
        "django",
        "flask",
        "fastapi",
        "spring",
        ".net",
        "docker",
        "kubernetes",
        "aws",
        "gcp",
        "azure",
        "terraform",
        "git",
        "linux",
        "graphql",
        "html",
        "css",
        "pytorch",
        "tensorflow",
        "kafka",
        "elixir",
        "haskell",
    ]
)
MIN_TECH_SKILLS = 4

# Affinda names skills like "Python (Programming Language)" or "React.js
# (Javascript Library)"; the label in brackets says it's a tech skill.
_TECH_LABEL = re.compile(
    r"\((programming language|python package|javascript library|framework|"
    r"version control system)\)",
    re.IGNORECASE,
)


def _is_tech_skill(skill: str) -> bool:
    if _TECH_LABEL.search(skill):
        return True
    name = re.sub(r"\s*\(.*?\)", "", skill).strip().lower()
    return name in _TECH_SKILLS or name.removesuffix(".js") in _TECH_SKILLS


def looks_like_software_cv(parsed: ParseResponse) -> bool:
    titles = [job.title or "" for job in parsed.work_experience]
    degrees = [
        " ".join(filter(None, (e.line, e.degree, e.field_of_study)))
        for e in parsed.education
    ]
    skills = {s.strip() for s in parsed.skills_flat if s.strip()}
    summary = parsed.summary or ""

    if not (any(titles) or any(degrees) or skills or summary.strip()):
        return True
    return (
        any(_TITLE.search(t) for t in titles)
        or any(_DEGREE.search(d) for d in degrees)
        or bool(_TITLE.search(summary))
        or sum(map(_is_tech_skill, skills)) >= MIN_TECH_SKILLS
    )
