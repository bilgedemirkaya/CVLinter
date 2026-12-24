"""The rule catalog: one entry per check this tool runs.

Every rule the product can report lives here, exactly once. Detectors emit
findings that reference a rule id; this module owns everything about the
rule that isn't specific to one CV:

- what it's called and why it matters
- the fix pattern: what a bad line looks like and what a good one looks like
- how urgent it is relative to other findings (`priority`, low = fix first)
- whether it's proven or still earning its place (`status`)

Two things depend on that being centralized. The report shows the fix
pattern next to the finding, because "opens with 'responsible for'" tells
someone the problem and only an example tells them the answer. And the
public /guide rule list is generated from this file
(`scripts/build_rule_catalog.py`), so the page can't drift from the code.

Word lists behind the judgment-ish rules (buzzwords, weak verbs) belong to
the recruiter co-founder; this file records the rule, not her taste.
"""

from typing import Literal

from pydantic import BaseModel

Lane = Literal["parse", "content"]
Status = Literal["stable", "experimental"]


class Rule(BaseModel):
    """Everything true about a check regardless of which CV it ran on."""

    id: str
    lane: Lane
    title: str
    # Why an ATS or a recruiter cares. Shown under the finding.
    why: str
    # The fix pattern. `bad` is optional: some rules (a missing phone
    # number) have nothing to show as "before".
    bad: str | None
    good: str
    # Fix order across the whole report, lower first. Parse errors that
    # break keyword matching outrank writing notes.
    priority: int
    status: Status = "stable"


def _rule(
    id: str,
    lane: Lane,
    title: str,
    why: str,
    good: str,
    priority: int,
    bad: str | None = None,
    status: Status = "stable",
) -> Rule:
    return Rule(
        id=id,
        lane=lane,
        title=title,
        why=why,
        bad=bad,
        good=good,
        priority=priority,
        status=status,
    )


# --- parse lane: the ATS couldn't read this correctly ------------------------

_PARSE_RULES = [
    _rule(
        "missing-name",
        "parse",
        "No name extracted",
        "The ATS files your application under your name. Without one your "
        "record can be unsearchable.",
        "Put your name alone on the first line, in normal body text, not "
        "inside a header, text box, or image.",
        priority=1,
    ),
    _rule(
        "missing-email",
        "parse",
        "No email extracted",
        "Without an email the ATS has no way to contact you, and some "
        "systems reject the application outright.",
        "One plain-text email on its own line near your name: jordan.reyes@example.com",
        priority=1,
    ),
    _rule(
        "missing-phone",
        "parse",
        "No phone number extracted",
        "Recruiters expect one, and some ATS filters treat a missing phone "
        "as an incomplete profile.",
        "Include the country code: +49 151 234 5678",
        priority=20,
    ),
    _rule(
        "missing-location",
        "parse",
        "No location extracted",
        "Recruiter searches filter by location. Without one you're missing "
        "from those results.",
        "City and country is enough: Berlin, Germany",
        priority=30,
    ),
    _rule(
        "employer-title-swap",
        "parse",
        "Employer and title crossed over",
        "Recruiters search by job title. A company name in the title field "
        "means their search never reaches you.",
        "Keep them on one line, title first, separated by a comma: "
        "Senior Software Engineer, Nova Analytics",
        bad="Nova Analytics / Senior Software Engineer (on separate lines, "
        "or in a two-column layout)",
        priority=2,
    ),
    _rule(
        "missing-role-dates",
        "parse",
        "Role has no dates",
        "ATS ranking weights recency. An undated role can be read as no "
        "experience at all.",
        "Right-align a plain range on the same line as the role: Mar 2022 – Present",
        priority=5,
    ),
    _rule(
        "empty-role",
        "parse",
        "Role has no bullets",
        "Everything you did in this role is invisible to keyword matching.",
        "Two to five bullets per role, each starting with a past-tense verb.",
        priority=3,
    ),
    _rule(
        "fragmented-bullets",
        "parse",
        "Bullets broke apart",
        "Fragmented bullets lose the keywords they were meant to carry.",
        "One bullet per line with a real bullet character, no line breaks "
        "inside a sentence, no tables.",
        priority=4,
    ),
    _rule(
        "missing-education-dates",
        "parse",
        "Education has no dates",
        "Some ATS treat undated education as incomplete and rank it lower.",
        "Oct 2015 – May 2019, on the same line as the institution.",
        priority=25,
    ),
    _rule(
        "education-fragment",
        "parse",
        "Stray text read as education",
        "An ATS lists it under your education as if it were a degree, next to "
        "the schools you actually attended.",
        "Keep degree names inside the education section, each on the same "
        "line as its school and dates.",
        bad="Master of Science (a phrase from the summary, listed as an entry "
        "with no school)",
        priority=21,
    ),
    _rule(
        "unparsed-degree",
        "parse",
        "Degree didn't parse cleanly",
        "Degree filters are common in ATS screens; a mangled degree field fails them.",
        "Spell it out on one line: BSc Computer Science, TU Berlin",
        priority=22,
    ),
    _rule(
        "duplicate-entry",
        "parse",
        "Entry parsed twice",
        "Duplicated entries make the CV look corrupted to a human reader.",
        "Usually caused by a layout the parser reads twice. Keep one "
        "column and no text boxes.",
        priority=10,
    ),
    _rule(
        "low-confidence-field",
        "parse",
        "Parser wasn't sure",
        "Low-confidence fields are the ones ATSs most often get wrong.",
        "Simplify the line the parser struggled with: plain text, one fact "
        "per line, no decorative separators.",
        priority=35,
    ),
    _rule(
        "projects-merged",
        "parse",
        "Two projects read as one",
        "One project's work gets filed under another's name. We re-separate "
        "them here when your own text makes the split clear, but the file is "
        "what other systems read, and they will merge it again.",
        "One project per line, name first, then the link, then the bullets "
        "underneath it.",
        bad="Meshpad (github.com/you/meshpad) Open source whiteboard. "
        "Visprobe (github.com/you/visprobe) Robustness evaluation. "
        "(all on one line, so the second name reads as part of the first)",
        priority=9,
    ),
    _rule(
        "project-missing-name",
        "parse",
        "Project has no name",
        "Nothing ties these lines to a project, so a reader can't tell what "
        "they describe and a keyword search can't attribute them.",
        "Name the project on its own line above its bullets.",
        priority=12,
    ),
    _rule(
        "scanned-document",
        "parse",
        "CV is a scanned image",
        "OCR extraction is far less reliable than reading real text, so "
        "every other check on this CV is less trustworthy too.",
        "Export a PDF from the source document instead of scanning or "
        "screenshotting it.",
        priority=0,
    ),
]

# --- content lane: readable, but weaker than it needs to be -----------------

_CONTENT_RULES = [
    _rule(
        "typo",
        "content",
        "Word looks misspelled",
        "A typo is the first thing a careful reader notices, and it reads as "
        "a CV nobody proofread. It takes seconds to fix.",
        "Software engineer building developer tools.",
        bad="Sofware engineer building developer tools.",
        priority=10,
    ),
    _rule(
        "weak-opener",
        "content",
        "Bullet opens with duty phrasing",
        "Recruiters skim for outcomes. A duty opener buries yours behind filler.",
        "Cut the ingestion pipeline's failure rate 40% by adding retries "
        "and dead-letter queues.",
        bad="Responsible for the ingestion pipeline and on-call rotation.",
        priority=12,
    ),
    _rule(
        "no-metric",
        "content",
        "Role shows no measurable outcome",
        "Numbers are what make a claim checkable: scale, speed, money, "
        "users, anything countable.",
        "Reduced p95 dashboard load from 2.7s to 1.5s for 900 weekly users.",
        bad="Improved dashboard performance for our users.",
        priority=11,
    ),
    _rule(
        "no-projects",
        "content",
        "Junior CV with no projects",
        "Only checked when you say you're junior. Early in a career, projects "
        "are the main proof of what you can build.",
        "PROJECTS: Expense splitter (github.com/you/split). Next.js app with "
        "Stripe payments, 40 active users.",
        priority=13,
    ),
    _rule(
        "off-target-title",
        "content",
        "Title points at a different role",
        "Only checked when you name the role you're applying for. A recruiter "
        "decides in seconds whether a CV fits; a title pointing elsewhere "
        "decides for them. Keep the job titles you held. Your summary is "
        "where you say what you're aiming for.",
        "Summary: Engineer building backend services, most recently the "
        "real-time API behind a 10M-user product.",
        bad="Summary: Frontend engineer with 5 years in React.",
        priority=16,
    ),
    _rule(
        "long-bullet",
        "content",
        "Bullet is too long to skim",
        "Bullets over two lines stop being skimmed, which means they stop being read.",
        "Split it: one claim per bullet, under about 30 words.",
        priority=40,
    ),
    _rule(
        "fragment-bullet",
        "content",
        "Bullet is a fragment",
        "A fragment spends a line without making a claim.",
        "Make it a full statement with a verb and an outcome.",
        bad="Various backend work.",
        priority=38,
    ),
    _rule(
        "first-person",
        "content",
        "Bullet uses first person",
        'CV convention is implied first person; a literal "I" reads as unedited.',
        'Drop the pronoun: "Designed the checkout test framework", not '
        '"I designed the checkout test framework".',
        bad="I designed the checkout A/B testing framework.",
        priority=42,
    ),
    _rule(
        "summary-buzzword",
        "content",
        "Summary leans on buzzwords",
        "Self-describing adjectives are unverifiable, so recruiters skip "
        "them and read the bullets instead.",
        "Senior full-stack engineer, 6 years on consumer products, "
        "TypeScript and Go, real-time systems at 250M-user scale.",
        bad="Passionate, results-driven engineer with a proven track record.",
        priority=15,
    ),
    _rule(
        "summary-length",
        "content",
        "Summary is too long",
        "A summary competes with your first role for attention and loses "
        "if it runs long.",
        "Two or three lines: what you are, how long, which stack, which domain.",
        priority=45,
    ),
    _rule(
        "skill-unevidenced",
        "content",
        "Skill listed but never shown",
        "A recruiter can't verify a skill no experience demonstrates; the "
        "strongest skills sections are receipts for the bullets.",
        "Either show the skill in a bullet, or drop it from the list.",
        priority=28,
    ),
    _rule(
        "skill-unlisted",
        "content",
        "Skill shown but not listed",
        "Keyword filters usually run on the skills section, so tech that "
        "only appears in prose can be missed.",
        "Add it to the skills section under the right category.",
        priority=26,
    ),
    _rule(
        "page-count",
        "content",
        "CV runs long",
        "Reviewers skim page one; extra pages dilute your strongest "
        "material rather than adding to it.",
        "One page under about 8 years of experience, two above it.",
        priority=32,
    ),
    _rule(
        "two-column",
        "content",
        "Layout looks like two columns",
        "Multi-column layouts are the most common cause of scrambled "
        "extraction on other ATSs, even when ours reads it.",
        "One column, top to bottom.",
        priority=6,
    ),
]

# --- content lane, LLM-assisted (only with CONTENT_LLM) ---------------------

_LLM_RULES = [
    _rule(
        "responsibility-phrasing",
        "content",
        "Describes responsibility, not impact",
        "What you were assigned says less than what changed because you were there.",
        "Rebuilt the checkout flow, lifting conversion 12%.",
        bad="Worked on the checkout flow with the payments team.",
        priority=13,
    ),
    _rule(
        "vague-claim",
        "content",
        "Claim without evidence",
        "Unevidenced claims read as filler, and inflated ones are exactly "
        "what recruiter-side screening now looks for.",
        "Cut p95 API latency 38%, from 210ms to 130ms, measured in New Relic.",
        bad="Improved performance by 300%.",
        priority=14,
    ),
    _rule(
        "tense-inconsistent",
        "content",
        "Tense is inconsistent",
        "Mixed tense inside one role reads as unedited text.",
        "Past tense throughout for past roles; present tense only for the "
        "role you're in now.",
        priority=44,
    ),
]

CATALOG: dict[str, Rule] = {
    rule.id: rule for rule in _PARSE_RULES + _CONTENT_RULES + _LLM_RULES
}


def rule_for(rule_id: str | None) -> Rule | None:
    return CATALOG.get(rule_id) if rule_id else None


def fix_hint(rule_id: str | None) -> str | None:
    """The good example, for showing next to a finding."""
    rule = rule_for(rule_id)
    return rule.good if rule else None
