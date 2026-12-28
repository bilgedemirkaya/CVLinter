"""The rule catalog: one entry per check this tool runs.

Every rule the product can report lives here, exactly once. Detectors emit
findings that reference a rule id; this module owns everything about the
rule that isn't specific to one CV:

- what it's called and why it matters
- the fix pattern: what a bad line looks like and what a good one looks like
- how urgent it is relative to other findings (`priority`, low = fix first)

The public /guide rule list is generated from this file
(`scripts/build_rule_catalog.py`), so the page can't drift from the code.

Word lists behind the judgment-ish rules (buzzwords, weak verbs) belong to
the recruiter co-founder; this file records the rule, not their taste.
"""

from typing import Literal

from pydantic import BaseModel

Lane = Literal["parse", "content"]


class Rule(BaseModel):
    """Everything true about a check regardless of which CV it ran on."""

    id: str
    lane: Lane
    title: str
    # Why an ATS or a recruiter cares. Shown on /guide.
    why: str
    # The fix pattern. `bad` is optional: some rules (a missing phone
    # number) have nothing to show as "before".
    bad: str | None
    good: str
    # Fix order across the whole report, lower first. Parse errors that
    # break keyword matching outrank writing notes.
    priority: int
    # judged by the AI writing check: the same file can get a different
    # answer on another day, which /guide says
    ai: bool = False


def _rule(
    id: str,
    lane: Lane,
    title: str,
    why: str,
    good: str,
    priority: int,
    bad: str | None = None,
) -> Rule:
    return Rule(
        id=id,
        lane=lane,
        title=title,
        why=why,
        bad=bad,
        good=good,
        priority=priority,
    )


# --- parse lane: the ATS couldn't read this correctly ------------------------

_PARSE_RULES = [
    _rule(
        "missing-name",
        "parse",
        "No name found",
        "Hiring software files your application under your name. Without one, "
        "recruiters may not be able to find you.",
        "Put your name alone on the first line, in normal body text, not "
        "inside a header, text box, or image.",
        priority=1,
    ),
    _rule(
        "missing-email",
        "parse",
        "No email found",
        "Without an email, a recruiter has no way to reply to your application.",
        "One plain-text email on its own line near your name: jordan.reyes@example.com",
        priority=1,
    ),
    _rule(
        "missing-phone",
        "parse",
        "No phone number found",
        "Recruiters often call to set up a first chat. Without a number they can "
        "only email.",
        "Include the country code: +49 151 234 5678",
        priority=20,
    ),
    _rule(
        "missing-location",
        "parse",
        "No location found",
        "Recruiters often search by location. Without one, you don't show up in those "
        "searches.",
        "City and country is enough: Berlin, Germany",
        priority=30,
    ),
    _rule(
        "employer-title-swap",
        "parse",
        "Job title and company swapped",
        "Recruiters search by job title. With a company name where the title should "
        "be, their search never finds you.",
        "Keep them on one line, title first, separated by a comma: "
        "Senior Software Engineer, Nova Analytics",
        bad="Nova Analytics / Senior Software Engineer (on separate lines, "
        "or in a two-column layout)",
        priority=2,
    ),
    _rule(
        "missing-role-dates",
        "parse",
        "Job has no dates",
        "Hiring software works out your years of experience from the dates. A job "
        "with none adds nothing to that total.",
        "Right-align a plain range on the same line as the role: Mar 2022 – Present",
        priority=5,
    ),
    _rule(
        "empty-role",
        "parse",
        "Job has no bullets",
        "Nothing you did in this job can be found when a recruiter searches.",
        "Two to five bullets per role, each starting with a past-tense verb.",
        priority=3,
    ),
    _rule(
        "misread-bullets",
        "parse",
        "Bullets joined or cut",
        "The parser returned your bullets differently from how they sit in the "
        "file: several run together, or one cut in the middle. Hiring software "
        "reads the parser's version.",
        "One bullet per line with a real bullet character, each a full "
        "sentence, no tables or text boxes.",
        priority=3,
    ),
    _rule(
        "fragmented-bullets",
        "parse",
        "Bullets broke apart",
        "Broken bullets lose the words they were meant to carry, so searches miss "
        "them.",
        "One bullet per line with a real bullet character, no line breaks "
        "inside a sentence, no tables.",
        priority=4,
    ),
    _rule(
        "missing-education-dates",
        "parse",
        "Education has no dates",
        "Without dates, a reader can't tell when you studied or whether you finished.",
        "Oct 2015 – May 2019, on the same line as the school.",
        priority=25,
    ),
    _rule(
        "education-fragment",
        "parse",
        "Stray text read as education",
        "Hiring software lists it under your education as if it were a degree, next to"
        " the schools you actually went to.",
        "Keep degree names inside the education section, each on the same "
        "line as its school and dates.",
        bad="Master of Science (a phrase from the summary, listed as an entry "
        "with no school)",
        priority=21,
    ),
    _rule(
        "unparsed-degree",
        "parse",
        "Degree not read cleanly",
        "Recruiter search tools can filter applicants by degree. If the parser can't "
        "read yours, you may not show up under it.",
        "Spell it out on one line: BSc Computer Science, TU Berlin",
        priority=22,
    ),
    _rule(
        "duplicate-entry",
        "parse",
        "Entry read twice",
        "The same entry twice makes the CV look broken to anyone reading it.",
        "Usually caused by a layout the software reads twice. Keep one column and no "
        "text boxes.",
        priority=10,
    ),
    _rule(
        "projects-merged",
        "parse",
        "Two projects read as one",
        "One project's work gets filed under another's name. We separate them here "
        "when your text makes it clear, but other software reads your file, not our "
        "preview, and will merge them again.",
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
        "Nothing ties these lines to a project, so a reader can't tell what they "
        "describe and a search can't match them to it.",
        "Name the project on its own line above its bullets.",
        priority=12,
    ),
    _rule(
        "scanned-document",
        "parse",
        "CV is a scanned image",
        "The software has to guess the letters from a picture, which goes wrong far "
        "more often than reading real text. Every other check on this CV is less "
        "reliable too.",
        "Save a PDF straight from your document instead of scanning or screenshotting "
        "it.",
        priority=0,
    ),
    _rule(
        "misread-letters",
        "parse",
        "Letters the PDF maps wrong",
        "The PDF tells software different letters from the ones on the page: "
        '"AY!E" for "AYŞE", or a "c" with a loose accent mark beside it for '
        '"ç". Searches for the right spelling miss you.',
        "Download the PDF from here, which maps every letter right. Or export "
        "again with XeLaTeX or LuaLaTeX, then copy your name out of the PDF "
        "to check it.",
        bad='Copying your name out of the PDF gives "AY!E"',
        priority=1,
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
        "Bullet opens with a duty",
        "Recruiters skim for results. Opening with a duty hides yours behind filler.",
        "Cut the ingestion pipeline's failure rate 40% by adding retries "
        "and dead-letter queues.",
        bad="Responsible for the ingestion pipeline and on-call rotation.",
        priority=12,
    ),
    _rule(
        "no-metric",
        "content",
        "Job shows no numbers",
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
        "Split it: one claim per bullet. We flag bullets over 45 words.",
        priority=40,
    ),
    _rule(
        "fragment-bullet",
        "content",
        "Bullet is a fragment",
        "A fragment uses up a line without saying what you did.",
        "Make it a full statement with a verb and an outcome.",
        bad="Various backend work.",
        priority=38,
    ),
    _rule(
        "first-person",
        "content",
        "Bullet uses first person",
        'CVs leave out "I" by convention. Writing it reads as unedited.',
        'Drop the pronoun: "Designed the checkout test framework", not '
        '"I designed the checkout test framework".',
        bad="I designed the checkout A/B testing framework.",
        priority=42,
    ),
    _rule(
        "summary-buzzword",
        "content",
        "Summary leans on buzzwords",
        'Recruiters can\'t check words like "passionate", so they skip them and read '
        "your bullets instead.",
        "Senior full-stack engineer, 6 years on consumer products, "
        "TypeScript and Go, real-time systems at 250M-user scale.",
        bad="Passionate, results-driven engineer with a proven track record.",
        priority=15,
    ),
    _rule(
        "summary-length",
        "content",
        "Summary is too long",
        "A summary competes with your first job for attention, and loses if it runs "
        "long.",
        "Two or three lines: what you are, how long, which stack, which domain.",
        priority=45,
    ),
    _rule(
        "skill-unevidenced",
        "content",
        "Skill listed but never shown",
        "A recruiter can't trust a skill no job or project shows. The best skills "
        "sections are backed up by your bullets.",
        "Either show the skill in a bullet, or drop it from the list.",
        priority=28,
    ),
    _rule(
        "skill-unlisted",
        "content",
        "Skill shown but not listed",
        "Recruiters usually search the skills section, so a tool that only appears in "
        "a sentence can be missed.",
        "Add it to the skills section under the right category.",
        priority=26,
    ),
    _rule(
        "page-count",
        "content",
        "CV runs long",
        "Readers skim page one. Extra pages water down your best work instead of "
        "adding to it.",
        "One page for a junior role. One or two pages otherwise.",
        priority=32,
    ),
    _rule(
        "two-column",
        "content",
        "Layout looks like two columns",
        "Some parsers read two columns straight across, mixing lines from both "
        "sides, even when ours reads it fine.",
        "One column, top to bottom.",
        priority=6,
    ),
]

# --- content lane, LLM-assisted (only with CONTENT_LLM) ---------------------

_LLM_RULES = [
    _rule(
        "responsibility-phrasing",
        "content",
        "Describes a duty, not a result",
        "What you were assigned says less than what changed because you were there.",
        "Rebuilt the checkout flow, lifting conversion 12%.",
        bad="Worked on the checkout flow with the payments team.",
        priority=13,
    ),
    _rule(
        "vague-claim",
        "content",
        "Claim with no proof",
        "Claims with no proof read as filler, and recruiters now watch for "
        "inflated ones.",
        "Cut p95 API latency 38%, from 210ms to 130ms, measured in New Relic.",
        bad="Improved performance by 300%.",
        priority=14,
    ),
    _rule(
        "tense-inconsistent",
        "content",
        "Mixed tenses",
        "Past and present tense mixed in one job reads as unedited.",
        "Past tense throughout for past roles; present tense only for the "
        "role you're in now.",
        priority=44,
    ),
]

CATALOG: dict[str, Rule] = {
    rule.id: rule
    for rule in _PARSE_RULES
    + _CONTENT_RULES
    + [r.model_copy(update={"ai": True}) for r in _LLM_RULES]
}


def rule_for(rule_id: str | None) -> Rule | None:
    return CATALOG.get(rule_id) if rule_id else None


def fix_hint(rule_id: str | None) -> str | None:
    """The good example, for showing next to a finding."""
    rule = rule_for(rule_id)
    return rule.good if rule else None
