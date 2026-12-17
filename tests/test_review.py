from locarness import review


def r(verdict="accept", findings=(), relied=()):
    return {"rules_checked": [], "existing_code_relied_on": list(relied), "findings": list(findings), "verdict": verdict}


def test_code_decides_from_the_findings_not_the_verdict_alone():
    crit = {"severity": "critical", "file": "sheet/refs.py", "problem": "A0 accepted", "fix": "reject row 0"}
    assert review.sends_back(r("accept", [crit]))  # a critical finding overrides an 'accept'
    assert review.sends_back(r("fix"))
    assert not review.sends_back(r("accept", [{**crit, "severity": "medium"}]))


def test_validate_rejects_wrong_shapes():
    assert isinstance(review.validate(r()), dict)
    assert "verdict" in review.validate({**r(), "verdict": "maybe"})
    assert "severity" in review.validate(r(findings=[{"severity": "low", "file": "x", "problem": "p", "fix": "f"}]))
    assert "not a JSON object" in review.validate([])


def test_feedback_names_findings_and_unchecked_code():
    fb = review.feedback(r("fix", [{"severity": "high", "file": "a.py", "problem": "p", "fix": "f"}], [{"function": "parse_ref", "checked": False}]))
    assert "[high] a.py: p -> f" in fb and "Not checked, only assumed: parse_ref" in fb


def test_prompt_carries_task_diff_and_checklist():
    msgs = review.prompt("Build X", "+x = 1", "## a.py")
    assert "Build X" in msgs[1]["content"] and "+x = 1" in msgs[1]["content"]
    assert "Which existing functions does your change rely on" in msgs[1]["content"]
    assert review.SCHEMA["required"] == ["rules_checked", "existing_code_relied_on", "findings", "verdict"]
