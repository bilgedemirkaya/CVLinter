"""The rule catalog is the single source of truth, so it must stay in sync
with what the detectors actually emit."""

import json

from app.rules import CATALOG, Rule
from app.services.content_lint import detect_content
from app.services.findings import detect_signals
from app.services.llm_lint import RULE_SEVERITY
from app.services.mapper import map_resume


def test_every_emitted_rule_is_in_the_catalog(sample_doc):
    """A finding with no catalog entry would show no fix hint, which is the
    drift this module exists to prevent."""
    parsed = map_resume(sample_doc)
    findings = detect_signals(sample_doc, parsed) + detect_content(sample_doc, parsed)
    emitted = {f.rule for f in findings}
    assert emitted, "the fixture should trigger findings"
    missing = sorted(emitted - CATALOG.keys())
    assert not missing, f"emitted but not catalogued: {missing}"


def test_llm_rules_are_catalogued():
    missing = sorted(set(RULE_SEVERITY) - CATALOG.keys())
    assert not missing, f"LLM rules not catalogued: {missing}"


def test_findings_carry_their_fix_hint(sample_doc):
    parsed = map_resume(sample_doc)
    findings = detect_signals(sample_doc, parsed) + detect_content(sample_doc, parsed)
    for finding in findings:
        rule = CATALOG[finding.rule]
        assert finding.fix_hint == rule.good
        # a content rule tagged onto a parse finding would move the score,
        # which content lint is never allowed to do
        assert finding.lane == rule.lane, f"{finding.rule} emitted in wrong lane"


def test_every_rule_says_what_good_looks_like():
    """A rule that can't show the fix isn't actionable, which is the whole
    point of the catalog."""
    for rule in CATALOG.values():
        assert rule.good.strip(), f"{rule.id} has no good example"
        assert rule.why.strip(), f"{rule.id} has no why"
        assert rule.title.strip(), f"{rule.id} has no title"
        # em dashes are banned in anything a user can see
        for text in (rule.title, rule.why, rule.good, rule.bad or ""):
            assert "—" not in text, f"{rule.id} has an em dash"


def test_priorities_are_distinct_enough_to_rank():
    """Ranking is the point: the top of the list must be unambiguous."""
    parse_priorities = [r.priority for r in CATALOG.values() if r.lane == "parse"]
    content_priorities = [r.priority for r in CATALOG.values() if r.lane == "content"]
    # the worst parse problems outrank the worst writing notes
    assert min(parse_priorities) < min(content_priorities)


def test_catalog_serializes_for_the_web_build():
    """scripts/build_rule_catalog.py ships this to the guide page."""
    payload = json.loads(
        json.dumps(
            [Rule.model_validate(r.model_dump()).model_dump() for r in CATALOG.values()]
        )
    )
    assert len(payload) == len(CATALOG)
    assert {"id", "lane", "title", "why", "good", "priority", "status"} <= set(
        payload[0]
    )
