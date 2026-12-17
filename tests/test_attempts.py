"""D-105 (R-239): one restart of an attempt a guard ended, at the attempt level."""
from locarness.attempts import run_attempts


def _ends(*endings):
    seen = []

    def attempt(k):
        seen.append(k)
        return endings[k - 1]
    return attempt, seen


def test_only_a_blocked_attempt_is_restarted_and_only_as_often_as_allowed():
    attempt, seen = _ends("blocked", "accepted")
    assert run_attempts(attempt, lambda e: e, 1) == ["blocked", "accepted"] and seen == [1, 2], (
        "D-105: a blocked attempt runs once more")
    for endings, restarts, n in ((("blocked", "blocked", "accepted"), 1, 2), (("accepted",), 1, 1), (("budget", "accepted"), 1, 1),
                                 (("blocked", "accepted"), 0, 1)):
        attempt, _ = _ends(*endings)
        assert len(run_attempts(attempt, lambda e: e, restarts)) == n, (
            "D-105: at most `restarts` restarts, none after an accepted or a budget ending")


def test_think_second_restarts_a_budget_ending_and_never_an_error_or_a_handback():
    from locarness.attempts import SAME, THINK_SECOND
    for endings, n in ((("budget", "accepted"), 2), (("blocked", "accepted"), 2), (("error", "accepted"), 1),
                       (("to_plan", "accepted"), 1), (("interrupted", "accepted"), 1), (("budget", "budget", "x"), 2)):
        attempt, _ = _ends(*endings)
        assert len(run_attempts(attempt, lambda e: e, 1, THINK_SECOND)) == n, (
            "D-117: blocked and budget restart once; error, to_plan and interrupted never")
    attempt, _ = _ends("budget", "accepted")
    assert len(run_attempts(attempt, lambda e: e, 1, SAME)) == 1, "D-105: SAME restarts only a blocked ending"


def test_the_second_attempt_thinks_under_think_second_and_keeps_the_model_under_same():
    from locarness.attempts import SAME, THINK_SECOND, escalation, model_for
    from locarness.fake import ScriptedModel
    from locarness.llm import OpenAICompatModel
    m = ScriptedModel([])
    assert model_for(m, THINK_SECOND, 1) is m and model_for(m, SAME, 2) is m and getattr(m, "profiles", []) == [], (
        "D-117: the first attempt and every SAME attempt keep the caller's model")
    client = OpenAICompatModel("q", "http://127.0.0.1:1/v1", thinking=False, label="arm")
    second = model_for(client, THINK_SECOND, 2)
    assert (second.thinking, second.effort, second.label, second.model) == (True, "medium", "arm/think", "q"), (
        "D-117: the second attempt runs with thinking at medium on the same model")
    assert escalation("same") is SAME
