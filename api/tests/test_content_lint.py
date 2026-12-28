"""Content lint: findings tally, never a grade; content lane, never scored."""

from app.checks.content import detect_content
from app.checks.parse_signals import detect_signals
from app.checks.profile import detect_profile
from app.models import Profile
from app.parsing.mapper import map_resume


def _lint(doc):
    """Content findings as /parse reports them before any answers."""
    parsed = map_resume(doc)
    return detect_content(doc, parsed) + detect_profile(doc, parsed, Profile()), parsed


def _doc(bullets, skills=None, raw_skill_annotations=None, meta=None, raw_text=None):
    return {
        "data": {
            "rawText": raw_text,
            "name": {"raw": "Jane Doe"},
            "emails": ["j@e.com"],
            "workExperience": [
                {
                    "organization": "Acme",
                    "jobTitle": "Engineer",
                    "dates": {"startDate": "2020-01-01", "isCurrent": True},
                    "jobDescription": "\n".join(f"• {b}" for b in bullets),
                }
            ],
            "education": [{"organization": "MIT"}],
            "skill": raw_skill_annotations or [],
            "skills": skills or [{"name": "Python"}],
        },
        "meta": meta or {},
    }


def test_weak_opener_is_to_fix():
    findings, _ = _lint(
        _doc(["Responsible for maintaining the payments dashboard every day"])
    )
    weak = [f for f in findings if f.rule == "weak-opener"]
    assert len(weak) == 1
    assert weak[0].lane == "content"
    assert weak[0].severity == "warning"
    assert '"responsible for"' in weak[0].message


def test_strong_bullets_pass():
    findings, _ = _lint(
        _doc(
            [
                "Rebuilt the ingest pipeline, cutting p99 latency 40%",
                "Led a team of 4 through the v2 migration in 6 weeks",
            ]
        )
    )
    assert not any(f.rule in ("weak-opener", "no-metric") for f in findings)


def test_no_metric_role_flagged():
    findings, _ = _lint(
        _doc(
            [
                "Built scalable features for the core product platform",
                "Improved performance of the main dashboard significantly",
            ]
        )
    )
    no_metric = [f for f in findings if f.rule == "no-metric"]
    assert len(no_metric) == 1
    assert no_metric[0].severity == "warning"


def test_long_bullet_and_first_person():
    long_bullet = "built " + "very " * 45 + "large systems"
    findings, _ = _lint(_doc([long_bullet, "I shipped the 2024 roadmap alone"]))
    rules = {f.rule for f in findings}
    assert "long-bullet" in rules
    assert "first-person" in rules
    assert all(
        f.severity == "info"
        for f in findings
        if f.rule in ("long-bullet", "first-person")
    )


def test_content_lane_has_no_errors(sample_doc):
    parsed = map_resume(sample_doc)
    findings = detect_content(sample_doc, parsed)
    assert findings, "expected some lint on the sample CV"
    assert all(f.lane == "content" for f in findings)
    assert all(f.severity in ("warning", "info") for f in findings)
    assert all(f.rule for f in findings)


def test_unevidenced_skills_aggregate():
    annotations = [
        {"raw": "Kubernetes", "parsed": {"name": "Kubernetes", "isSoftware": True}},
        {
            "raw": "Rust,",
            "parsed": {"name": "Rust (Programming Language)", "isSoftware": True},
        },
    ]
    findings, _ = _lint(
        _doc(
            ["Shipped the payments dashboard used by 3 teams"],
            raw_skill_annotations=annotations,
            raw_text="EXPERIENCE\nAcme\nSKILLS\nKubernetes, Rust",
        )
    )
    unevidenced = [f for f in findings if f.rule == "skill-unevidenced"]
    assert len(unevidenced) == 1  # one aggregate finding, not one per skill
    assert "Kubernetes" in unevidenced[0].message
    assert "Rust" in unevidenced[0].message


def test_no_skills_findings_without_a_skills_section():
    """Without a raw skills heading there's no ground truth for what the
    candidate explicitly listed; comparing bullets against it would
    fabricate a claim about a section that doesn't exist. Misfire found on
    a real CV: no skills section at all, yet Affinda tagged over a hundred
    "skills" from plain prose (job titles, generic nouns like
    "architecture" read as "AutoCAD Architecture"), and the old
    source-field proxy mistook a chunk of that noise for an explicit list."""
    annotations = [
        {"raw": "Kubernetes", "parsed": {"name": "Kubernetes", "isSoftware": True}},
    ]
    findings, _ = _lint(
        _doc(
            ["Shipped the payments dashboard used by 3 teams"],
            raw_skill_annotations=annotations,
        )
    )
    assert not any(f.rule in ("skill-unevidenced", "skill-unlisted") for f in findings)


def test_unlisted_uses_skills_section_text_not_source():
    """Affinda dedupes: a skill in both a bullet and the skills section gets
    one annotation sourced from the bullet. The raw text decides listed-ness."""
    annotations = [
        # listed in the skills section, but annotation points at the bullet
        {
            "raw": "TypeScript,",
            "parsed": {
                "name": "TypeScript",
                "isSoftware": True,
                "source": {"section": "workExperience"},
            },
        },
        # genuinely only in a bullet -> the one honest suggestion
        {
            "raw": "XML",
            "parsed": {
                "name": "Extensible Markup Language (XML)",
                "isSoftware": True,
                "source": {"section": "workExperience"},
            },
        },
    ]
    findings, _ = _lint(
        _doc(
            ["Standardized TypeScript structures, cutting XML ingestion 30%"],
            raw_skill_annotations=annotations,
            raw_text="EXPERIENCE\nAcme\nSKILLS\nLanguages: TypeScript, Python",
        )
    )
    unlisted = [f for f in findings if f.rule == "skill-unlisted"]
    assert len(unlisted) == 1
    assert "TypeScript" not in unlisted[0].message
    # reported in the candidate's words, not the normalizer's
    assert "XML" in unlisted[0].message
    assert "Extensible Markup Language" not in unlisted[0].message


def test_unlisted_never_suggests_parser_inventions():
    annotations = [
        # prose fragment normalized into a product ("scoring engine" -> game engine)
        {
            "raw": "engine,",
            "parsed": {
                "name": "UNIGINE Engine",
                "isSoftware": True,
                "source": {"section": "project"},
            },
        },
        # cross-domain rename: the parser's taxonomy, not the candidate's skill
        {
            "raw": "V3",
            "parsed": {
                "name": "Hl7 V3",
                "isSoftware": True,
                "category": "Health Care",
                "source": {"section": "workExperience"},
            },
        },
        # renamed beyond recognition (CVLinter -> Clinker)
        {
            "raw": "CVLinter",
            "parsed": {
                "name": "Clinker",
                "isSoftware": True,
                "source": {"section": "project"},
            },
        },
    ]
    findings, _ = _lint(
        _doc(
            ["Architected the scoring engine for the V3 CVLinter platform"],
            raw_skill_annotations=annotations,
            raw_text="EXPERIENCE\nAcme\nSKILLS\nLanguages: Python",
        )
    )
    assert not any(f.rule == "skill-unlisted" for f in findings)


def test_summary_buzzwords_flagged():
    doc = _doc(["Cut costs 20% across 3 services"])
    doc["data"]["summary"] = {
        "raw": "Passionate, results-driven team player with a proven track record."
    }
    findings, _ = _lint(doc)
    buzz = [f for f in findings if f.rule == "summary-buzzword"]
    assert len(buzz) == 1
    assert buzz[0].severity == "warning"
    assert '"passionate"' in buzz[0].message


def test_clean_summary_not_flagged():
    doc = _doc(["Cut costs 20% across 3 services"])
    doc["data"]["summary"] = {
        "raw": "Backend engineer, 6 years on payment systems at bank scale."
    }
    findings, _ = _lint(doc)
    assert not any(f.rule and f.rule.startswith("summary-") for f in findings)


def test_long_summary_flagged():
    doc = _doc(["Cut costs 20% across 3 services"])
    doc["data"]["summary"] = {"raw": "engineer " * 75}
    findings, _ = _lint(doc)
    assert any(f.rule == "summary-length" for f in findings)


def test_page_count_rule():
    meta = {"pages": [{"pageIndex": i, "width": 600.0} for i in range(3)]}
    findings, _ = _lint(_doc(["Cut costs 20% across 3 services"], meta=meta))
    pages = [f for f in findings if f.rule == "page-count"]
    assert len(pages) == 1
    assert "3 pages" in pages[0].message


def test_two_column_layout_detected():
    def entry(x0):
        return {
            "organization": f"Org{x0}",
            "jobTitle": "Engineer",
            "dates": {"startDate": "2020-01-01"},
            "jobDescription": "• Shipped 3 things",
            "rectangle": {"x0": x0, "x1": x0 + 200, "pageIndex": 0},
        }

    doc = {
        "data": {
            "name": {"raw": "Jane Doe"},
            "emails": ["j@e.com"],
            # two entries anchored at the left margin, two in a right column
            "workExperience": [entry(40), entry(40), entry(340), entry(340)],
            "education": [{"organization": "MIT"}],
            "skills": [{"name": "Python"}],
        },
        "meta": {"pages": [{"pageIndex": 0, "width": 600.0}]},
    }
    findings, _ = _lint(doc)
    assert any(f.rule == "two-column" for f in findings)

    # single-column: same entries all at the left margin -> no flag
    doc["data"]["workExperience"] = [entry(40) for _ in range(4)]
    findings, _ = _lint(doc)
    assert not any(f.rule == "two-column" for f in findings)

    # the PDF's own layout wins over Affinda's entry positions: it flagged a
    # one-column CV whose dates sit right of each job line (2026-12-28)
    doc["data"]["workExperience"] = [entry(40), entry(40), entry(340), entry(340)]
    doc["meta"]["columns"] = [1]
    findings, _ = _lint(doc)
    assert not any(f.rule == "two-column" for f in findings)
    doc["meta"]["columns"] = [1, 2]
    findings, _ = _lint(doc)
    assert any(f.rule == "two-column" for f in findings)


def test_scanned_cv_is_a_parse_lane_warning():
    doc = _doc(["Cut costs 20% across 3 services"], meta={"isOcrd": True})
    parsed = map_resume(doc)
    signals = detect_signals(doc, parsed)
    scanned = [s for s in signals if s.field_path == "document"]
    assert len(scanned) == 1
    assert scanned[0].lane == "parse"
    assert scanned[0].severity == "warning"
    assert "scanned image" in scanned[0].message


def test_lint_line_reevaluates_a_rewrite():
    """The inline-rewrite loop: same deterministic rules, one line at a
    time, so 'is it better now?' has an honest answer."""
    from app.checks.content import lint_line

    before = lint_line(
        "Responsible for maintaining the ingestion pipeline", "bullet", frozenset()
    )
    assert [h.rule for h in before.hits] == ["weak-opener"]
    assert before.has_metric is False

    after = lint_line(
        "Rebuilt the ingestion pipeline, cutting failures 40%", "bullet", frozenset()
    )
    assert after.hits == []
    assert after.has_metric is True


def test_lint_line_endpoint(client):
    line = {"kind": "bullet", "skills": []}
    r = client.post(
        "/lint/line", json={"text": "I designed the checkout testing framework", **line}
    )
    assert r.status_code == 200
    body = r.json()
    assert [h["rule"] for h in body["hits"]] == ["first-person"]
    assert "weak-opener" in body["checked"]
    assert body["has_metric"] is False
    assert client.post("/lint/line", json={"text": "  ", **line}).status_code == 400


def test_bold_markers_do_not_hide_a_rule_from_the_recheck():
    """Bolding is formatting. Wrapping the opener in the editor's markers
    must not make weak-opener stop firing on the rewrite."""
    from app.checks.content import lint_line

    hits = lint_line(
        "**Responsible for** the ingestion pipeline and on-call", "bullet", frozenset()
    )
    assert [h.rule for h in hits.hits] == ["weak-opener"]


def test_a_summary_edit_is_checked_with_the_summary_rules():
    """Misfire: an edited summary was judged by the bullet rules, so one that
    still said "Passionate" got "Looks good now." and a 46-word one was told
    to split. The summary rules run now, with the summary's own limit."""
    from app.checks.content import lint_line

    summary = "Passionate backend engineer " + "building payment systems " * 14
    lint = lint_line(summary, "summary", frozenset())
    assert [h.rule for h in lint.hits] == ["summary-buzzword"]
    assert "weak-opener" not in lint.checked


def test_the_recheck_and_the_report_say_the_same_thing():
    """One rule set: every line rule the report raises on a bullet is what
    the one-line check raises on the same text."""
    from app.checks.content import lint_line

    bullets = [
        "Responsible for the ingestion pipeline",
        "I built the billing service in Go, cutting latency 30%",
        "Kafka consumers",
    ]
    findings, _ = _lint(_doc(bullets))
    for bullet in bullets:
        report = sorted(
            f.rule for f in findings if f.detected_value == bullet and f.rule != "typo"
        )
        line = sorted(h.rule for h in lint_line(bullet, "bullet", frozenset()).hits)
        assert report == line, bullet


def test_a_typo_carries_its_one_click_fix_in_the_words_case():
    findings, _ = _lint(
        _doc(["Sofware engineer building developer tools for payments"])
    )
    typo = next(f for f in findings if f.rule == "typo")
    assert typo.quick_fix is not None
    assert (typo.quick_fix.find, typo.quick_fix.replace) == ("Sofware", "Software")


def test_a_leading_i_can_be_dropped_in_one_click():
    findings, _ = _lint(
        _doc(["I designed the checkout testing framework for the web team"])
    )
    fp = next(f for f in findings if f.rule == "first-person")
    assert fp.quick_fix is not None
    assert (fp.quick_fix.find, fp.quick_fix.replace) == ("I d", "D")


def test_no_quick_fix_when_dropping_one_i_would_not_clear_it():
    """ "my" stays after the fix, so the problem would survive the click."""
    findings, _ = _lint(
        _doc(["I rebuilt my team's release process for the mobile apps"])
    )
    fp = next(f for f in findings if f.rule == "first-person")
    assert fp.quick_fix is None


def test_writing_rules_without_one_right_answer_get_no_quick_fix():
    findings, _ = _lint(
        _doc(["Responsible for maintaining the payments dashboard every day"])
    )
    assert all(f.quick_fix is None for f in findings if f.rule != "typo")


def test_summary_first_person_can_be_dropped_in_one_click():
    from app.checks.content import drop_sentence_i

    text = "I'm a backend engineer. I have built payment systems for 6 years."
    fix = drop_sentence_i(text)
    assert fix is not None
    assert fix.find == text
    assert fix.replace == "A backend engineer. Built payment systems for 6 years."


def test_no_summary_quick_fix_when_my_would_remain():
    from app.checks.content import drop_sentence_i

    assert drop_sentence_i("I lead my team's platform work.") is None


def test_unlisted_skips_platforms_and_sentence_phrases():
    """Misfires on real CVs (2026-12-27): a profile site, a phrase from a
    sentence, a long product name and a list were each suggested as a tool
    to add to the skills section."""
    raws = ["LinkedIn", "AI chatbot", "Intel Math Kernel Library", "REST, RESTful"]
    annotations = [
        {"raw": raw, "parsed": {"name": raw, "isSoftware": True}} for raw in raws
    ]
    findings, _ = _lint(
        _doc(
            ["Shipped an AI chatbot on REST, RESTful APIs, shared on LinkedIn"],
            raw_skill_annotations=annotations,
            raw_text="EXPERIENCE\nAcme\nSKILLS\nLanguages: Python",
        )
    )
    assert [f for f in findings if f.rule == "skill-unlisted"] == []


def test_bullets_that_open_the_same_way_keep_their_own_problems():
    """The web used to find a problem's line by its first 60 characters, so
    two bullets sharing an opening got each other's problems."""
    opening = "Responsible for maintaining the payments dashboard and the "
    first, second = opening + "alerts", opening + "on-call rota I ran"
    findings, _ = _lint(_doc([first, second]))
    by_line = {}
    for f in findings:
        if f.field_path.startswith("work_experience[0].bullets["):
            by_line.setdefault(f.detected_value, set()).add(f.rule)
    assert by_line[first] == {"weak-opener"}
    assert by_line[second] == {"weak-opener", "first-person"}
    paths = {
        f.detected_value: f.field_path for f in findings if f.rule == "weak-opener"
    }
    assert paths == {
        first: "work_experience[0].bullets[0]",
        second: "work_experience[0].bullets[1]",
    }
