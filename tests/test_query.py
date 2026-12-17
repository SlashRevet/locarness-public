import pytest

from locarness import query
from locarness.store import Store


@pytest.fixture
def s(tmp_path):
    st = Store(tmp_path / "p.db")
    st.add_domain("auth", "Authentication", kind="code", description="login and tokens")
    st.add_domain("plan", "Plan")
    return st


def test_domain_page_collects_what_is_open_and_binding(s):
    b = s.add_block("auth", "Tokens expire after 15 minutes.", important=True)
    s.add_block("auth", "small talk")
    d = s.add_record("D", "15-minute tokens", domains=["auth"], worked_out_in=[b.seq])
    s.supersede(d, "10-minute tokens")
    s.add_record("Q", "Refresh tokens?", domains=["auth"], status="open")
    p = s.add_item("Refresh", "g", primary="auth", accept="pytest")
    page = query.domain_page(s, "auth")
    assert [r.title for r in page.decisions] == ["10-minute tokens"]  # superseded ones are not loaded
    assert [r.id for r in page.open_items] == [p]
    assert [r.title for r in page.open_questions] == ["Refresh tokens?"]
    assert [x.label for x in page.important] == ["AUTH.1"]
    assert page.block_count == 2


def test_history_pages_through_a_domain(s):
    for i in range(5):
        s.add_block("auth", f"b{i}")
        s.add_block("plan", f"p{i}")
    first, cursor = query.history(s, "auth", limit=2)
    assert [b.text for b in first] == ["b0", "b1"]
    second, cursor = query.history(s, "auth", after_seq=cursor, limit=2)
    assert [b.text for b in second] == ["b2", "b3"]
    last, cursor = query.history(s, "auth", after_seq=cursor, limit=2)
    assert [b.text for b in last] == ["b4"] and cursor is None


def test_decisions_carry_their_provenance(s):
    b1 = s.add_block("auth", "discussion")
    s.add_record("D", "Decided", domains=["auth"], worked_out_in=[b1.seq])
    [(rec, anchors)] = query.decisions(s, domain="auth")
    assert rec.title == "Decided" and anchors == ["auth.1"]


def test_map_lists_what_exists(s):
    s.add_record("D", "A decision", domains=["plan"])
    s.add_record("Q", "A question", domains=["plan"], status="open")
    m = query.map_view(s)
    assert m["domains"] == [("auth", "Authentication"), ("plan", "Plan")]
    assert [r.title for r in m["open_questions"]] == ["A question"]
    assert [r.title for r in m["recent_decisions"]] == ["A decision"]
