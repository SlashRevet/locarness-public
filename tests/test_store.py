import pytest

from locarness.store import Store, StoreError, block_ref


@pytest.fixture
def s(tmp_path):
    st = Store(tmp_path / "p.db")
    st.add_domain("auth", "Authentication", kind="code")
    st.add_domain("plan", "Plan and roadmap")
    st.add_domain("db", "Database", kind="code")
    return st


def test_blocks_get_per_domain_counters_and_global_seq(s):
    a = s.add_block("auth", "first auth block")
    b = s.add_block("plan", "a plan block")
    c = s.add_block("auth", "second auth block", important=True)
    assert (a.anchor, b.anchor, c.anchor) == ("auth.1", "plan.1", "auth.2")
    assert a.seq < b.seq < c.seq
    assert c.label == "AUTH.2"  # case = importance


def test_headings_have_no_anchor(s):
    h = s.add_block("plan", "Goals", kind="heading")
    p = s.add_block("plan", "text")
    assert h.anchor == "" and p.anchor == "plan.1"


def test_resolve_is_case_insensitive_and_supports_ranges(s):
    for i in range(5):
        s.add_block("auth", f"block {i}")
    assert [b.text for b in s.resolve("[AUTH.2]")] == ["block 1"]
    assert [b.anchor for b in s.resolve("auth.2-4")] == ["auth.2", "auth.3", "auth.4"]
    with pytest.raises(StoreError):
        s.resolve("auth.99")


def test_retag_keeps_old_anchor_resolvable(s):
    b = s.add_block("auth", "this is really about the database")
    new = s.retag(b.seq, "db")
    assert new == "db.1"
    assert s.resolve("auth.1")[0].seq == b.seq  # old alias still works (D-022)
    assert s.resolve("db.1")[0].seq == b.seq
    assert s.block(b.seq).anchor == "db.1" and s.block(b.seq).tag == "db"
    # the counter is never reused
    assert s.add_block("auth", "next").anchor == "auth.2"


def test_unknown_domains_are_refused(s):
    with pytest.raises(StoreError):
        s.add_block("money", "x")
    with pytest.raises(StoreError):
        s.add_domain("Bad Tag", "x")


def test_records_supersede_and_keep_history(s):
    b1 = s.add_block("auth", "we discussed tokens")
    d1 = s.add_record("D", "Use JWT", domains=["auth"], worked_out_in=[b1.seq])
    d2 = s.supersede(d1, "Use opaque session tokens", "JWT revocation is too hard")
    assert (d1, d2) == ("D-001", "D-002")
    old, new = s.record(d1), s.record(d2)
    assert old.status == "superseded" and new.status == "active"
    assert new.supersedes == d1 and new.domains == ("auth",)
    assert (d1, block_ref(b1.seq), "worked_out_in") in old.links
    assert [e["status"] for e in s.history(d1)] == ["active", "superseded"]
    assert [r.id for r in s.records(kind="D", status="active")] == [d2]


def test_status_must_fit_the_kind(s):
    q = s.add_record("Q", "Which token?", domains=["auth"], status="open")
    with pytest.raises(StoreError):
        s.set_status(q, "approved")
    s.set_status(q, "done")
    assert s.record(q).status == "done"


def test_links_require_existing_targets(s):
    d = s.add_record("D", "x", domains=["auth"])
    with pytest.raises(StoreError):
        s.link(d, "D-999", "answers")
    with pytest.raises(StoreError):
        s.link(d, "#999", "worked_out_in")
    s.link(d, "sym:auth.login", "touches")


def test_plan_item_lifecycle_and_runs(s):
    p = s.add_item("Token refresh", "refresh tokens before expiry", primary="auth", touches=["db"], accept="pytest tests/auth")
    assert s.record(p).status == "proposed" and s.record(p).domains == ("auth", "db")
    assert s.item(p)["primary_tag"] == "auth"
    with pytest.raises(StoreError):
        s.start_run(p)  # not approved yet (D-014)
    s.set_status(p, "approved")
    ex = s.start_exchange()
    run = s.start_run(p, ex)
    assert s.record(p).status == "active"
    sid = s.add_step(mode="code", prompt="[]", output="{}", exchange_id=ex, run_id=run, fed=["D-001", "#3"], queried=["auth.2"])
    assert sid == "T-0001"
    assert s.provenance(sid) == {"fed": ["D-001", "#3"], "queried": ["auth.2"], "cited": []}
    s.end_run(run, "accepted", commit_sha="abc123")
    assert s.record(p).status == "done"


def test_search_finds_blocks_and_records(s):
    s.add_block("auth", "Passwords are hashed with argon2")
    s.add_block("plan", "Ship the beta in November")
    s.add_record("D", "Hash passwords with argon2", domains=["auth"])
    refs = [r for r, _ in s.search("argon2")]
    assert set(refs) == {"auth.1", "D-001"}
    assert [r for r, _ in s.search("argon2", domain="plan")] == []
    assert s.search("   ") == []


def test_reopening_keeps_everything(tmp_path):
    path = tmp_path / "p.db"
    s1 = Store(path)
    s1.add_domain("plan", "Plan")
    s1.add_block("plan", "persisted")
    s1.close()
    s2 = Store(path)
    assert s2.resolve("plan.1")[0].text == "persisted"
    assert s2.add_block("plan", "next").anchor == "plan.2"


def test_sim1_generated_text_is_never_a_source(s):
    original = s.add_block("auth", "we decided on argon2", author="user")
    summary = s.add_block("auth", "Run 1 on P-001: accepted", author="tool")
    ev = s.add_record("EV", "tests: exit 0", domains=["auth"], author="code")
    focus = s.add_record("F", "Goal: auth", domains=["auth"])
    d = s.add_record("D", "Use argon2", domains=["auth"], worked_out_in=[original.seq])  # allowed
    s.link(d, ev, "worked_out_in")  # EV records are ground truth: allowed
    for bad in (block_ref(summary.seq), focus, "file:auth.py"):
        with pytest.raises(StoreError, match="SIM-1"):
            s.link(d, bad, "worked_out_in")
    with pytest.raises(StoreError, match="SIM-1"):
        s.add_record("D", "From a summary", domains=["auth"], worked_out_in=[summary.seq])
    assert [r.title for r in s.records(kind="D")] == ["Use argon2"]  # the refused record was not created
    assert s.db.execute("SELECT COUNT(*) FROM metrics WHERE name = 'sim1_refused'").fetchone()[0] == 4


def test_lookup1_search_says_what_it_searched_and_warns_on_a_broken_index(s):
    b = s.add_block("auth", "Passwords are hashed with argon2")
    s.add_block("plan", "Ship the beta")
    s.add_record("D", "Hash with argon2", domains=["auth"])
    rep = s.search_report("bcrypt")
    assert rep["hits"] == [] and rep["index_complete"]
    assert rep["searched"] == "0 hits for 'bcrypt' in 2 blocks and 1 records"
    assert "in 1 blocks and 1 records in domain 'auth'" in s.search_report("argon2", domain="auth")["searched"]
    # simulate an index that lost a document: the empty answer must now say it may be wrong
    s.db.execute("INSERT INTO blocks_fts(blocks_fts, rowid, text) VALUES ('delete', ?, ?)", (b.seq, b.text))
    rep = s.search_report("argon2")
    assert not rep["index_complete"] and "WARNING: the search index is incomplete (1/2 blocks" in rep["searched"]
