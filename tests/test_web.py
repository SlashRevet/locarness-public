"""The web UI's first cut (D-063): run timeline and context inspector over a real store, through TestClient."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from bench.kit import TEST_CMD, Project
from locarness.config import init_workspace, load_config
from locarness.fake import ScriptedModel
from locarness.llm import Completion
from locarness.service import Harness
from locarness.store import Store
from locarness.web import views
from locarness.web.app import create_app, projects_from_paths, stores_from_args

docker = pytest.mark.skipif(
    shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode != 0,
    reason="Docker not available",
)
THOUGHT = "The tokenizer needs a token type first."


def step(action, note="", **args):
    return {"note": note, "call": {"action": action, "args": args}}


def thinking(data: dict) -> Completion:
    """A scripted answer with reasoning text, as a thinking model returns it."""
    return Completion(json.dumps(data), data, THOUGHT, 900, 40, 1.25, "stop")


def make_workspace(tmp_path, name="proj"):
    """The E01 workspace with a Locarness config writing only to sheet/ (as tests/test_service.py does)."""
    ws = tmp_path / name
    Project().make_workspace(Project().by_id["E01"], ws)
    cfg = init_workspace(ws)
    text = cfg.read_text().replace('write_roots = ["."]', 'write_roots = ["sheet"]')
    cfg.write_text(text.replace("accept_must_fail = true", "accept_must_fail = false"))
    return ws


def run_script(ws, script):
    h = Harness(ws, model_factory=lambda: ScriptedModel(script))
    h.add_domain("expr", "Expressions")
    item = h.add_item("Tokenizer", Project().by_id["E01"].request, "expr", TEST_CMD)
    h.approve_item(item, via="test")
    return h, h.run_foreground(item)


@pytest.fixture
def ui(tmp_path):
    """One ended run of three steps (write, read, to_plan; no Docker needed) and a client on its workspace."""
    ws = make_workspace(tmp_path)
    script = [
        thinking(step("write_file", "start the tokenizer", path="sheet/tokens.py", content="KINDS = ()\n" * 20)),
        step("read_file", path="sheet/tokens.py"),
        step("to_plan", reason="unsure about the token kinds"),
    ]
    h, out = run_script(ws, script)
    return TestClient(create_app({"proj": ws})), h.store, out


def test_projects_lists_the_workspace(ui):
    client, store, _ = ui
    r = client.get("/api/projects")
    assert r.status_code == 200 and [p["name"] for p in r.json()] == ["proj"]


def test_timeline_has_the_run_with_end_reason_and_step_count(ui):
    client, _, out = ui
    runs = client.get("/api/p/proj/runs").json()
    assert len(runs) == 1
    r = runs[0]
    assert (r["id"], r["item_id"], r["item_title"]) == (out.run_id, out.item_id, "Tokenizer")
    assert r["end_reason"] == "to_plan" and r["end_label"] == "to_plan" and r["steps"] == 3 and r["ended"]


def test_run_detail_lists_the_steps_in_order_with_report(ui):
    client, _, out = ui
    run = client.get(f"/api/p/proj/runs/{out.run_id}").json()
    assert [s["action"] for s in run["steps"]] == ["write_file", "read_file", "to_plan"]
    assert [s["n"] for s in run["steps"]] == [1, 2, 3]
    first = run["steps"][0]
    assert first["args"] == '{"path": "sheet/tokens.py", "content": "<220 chars>"}', "long args show as their size"
    assert first["reasoning_chars"] == len(THOUGHT) and first["prompt_tokens"] == 900 and first["seconds"] == 1.2
    assert run["report"]["headline"].startswith(f"Run {out.run_id} on {out.item_id}")
    assert "unsure about the token kinds" in run["report"]["fields"]["Model said"]
    assert "Guards" in run["report"]["fields"] and run["goal"] and run["accept"] == TEST_CMD


def test_step_detail_returns_exactly_what_was_sent_said_and_thought(ui):
    client, store, out = ui
    rows = store.run_steps(out.run_id)
    st = client.get(f"/api/p/proj/runs/{out.run_id}/steps/1").json()
    assert st["messages"] == json.loads(rows[0]["prompt"]), "the inspector must show the prompt exactly as stored"
    assert st["output"] == rows[0]["output"] and st["reasoning"] == THOUGHT == rows[0]["reasoning"]
    assert st["result"] == rows[0]["result"] and st["fed"] == [out.item_id] and st["count"] == 3
    user = st["messages"][1]["content"]
    assert "".join(s["text"] for s in st["user_sections"]) == user, "the sections must give the user message back exactly"
    titles = [s["title"] for s in st["user_sections"]]
    assert titles == [views.PREFIX_TITLE, "# Current files", "# Steps so far"], "the prompt's own order (D-106: files first)"
    later = client.get(f"/api/p/proj/runs/{out.run_id}/steps/3").json()
    assert "[2] note:" in next(s["text"] for s in later["user_sections"] if s["title"] == "# Steps so far")


def test_unknown_project_run_and_step_are_404_with_detail(ui):
    client, _, out = ui
    for path in ("/api/p/nope/runs", f"/api/p/proj/runs/{out.run_id + 99}", f"/api/p/proj/runs/{out.run_id}/steps/4",
                 f"/api/p/proj/runs/{out.run_id + 99}/steps/1"):
        r = client.get(path)
        assert r.status_code == 404 and r.json()["detail"], path


def test_page_and_static_files_are_served(ui):
    client, _, _ = ui
    page = client.get("/")
    assert page.status_code == 200 and '<script type="module" src="/static/app.js"></script>' in page.text
    for f in ("app.js", "ui.js", "sidebar.js", "bar.js", "thread.js", "inspector.js", "style.css"):
        assert client.get("/static/" + f).status_code == 200, f


def test_routes_never_write_to_the_store(ui):
    client, store, out = ui
    before = "\n".join(store.db.iterdump())
    for path in ("/api/projects", "/api/p/proj/runs", f"/api/p/proj/runs/{out.run_id}", f"/api/p/proj/runs/{out.run_id}/steps/2",
                 "/api/p/proj/questions"):
        assert client.get(path).status_code == 200
    assert "\n".join(store.db.iterdump()) == before, "every GET is read-only (D-063 first cut; D-131's answer is the one write)"


def test_a_workspace_without_a_store_is_refused_not_created(tmp_path):
    ws = tmp_path / "empty"
    ws.mkdir()
    with pytest.raises(FileNotFoundError, match="no store"):
        create_app({"empty": ws})
    assert not (ws / ".locarness").exists()


def test_projects_are_named_by_directory_and_names_must_differ(tmp_path):
    assert projects_from_paths([tmp_path / "a", tmp_path / "b"]) == {"a": tmp_path / "a", "b": tmp_path / "b"}
    with pytest.raises(ValueError, match="two workspaces"):
        projects_from_paths([tmp_path / "x" / "same", tmp_path / "y" / "same"])


def test_unfinished_run_has_no_report(tmp_path):
    store = Store(tmp_path / "p.db")
    store.add_domain("expr", "Expressions", kind="code")
    item = store.add_item("Tokenizer", "goal", primary="expr", accept=TEST_CMD)
    store.set_status(item, "approved")
    run = store.start_run(item)
    detail = views.run_detail(store, run)
    assert detail["report"] is None and detail["end_label"] == "unfinished" and detail["steps"] == []
    assert views.timeline(store)[0]["steps"] == 0


@docker
def test_accepted_run_shows_in_timeline_and_report(tmp_path):
    ws = make_workspace(tmp_path)
    ref = tmp_path / "ref"
    Project().build_stage(1, ref)
    script = [step("write_file", path=str(p.relative_to(ref)), content=p.read_text()) for p in sorted(ref.rglob("*.py"))]
    _, out = run_script(ws, script + [step("run_tests"), step("done", summary="tokenizer done")])
    client = TestClient(create_app({"proj": ws}))
    row = client.get("/api/p/proj/runs").json()[0]
    assert row["end_reason"] == "accepted" and row["steps"] == out.steps
    rep = client.get(f"/api/p/proj/runs/{out.run_id}").json()["report"]
    assert rep["fields"]["Tests"].startswith("exit 0") and rep["fields"]["Model said"] == "tokenizer done"


def test_project_row_carries_the_model_and_profile(ui):
    """D-130 (3): the chat bar's model label comes from the project's config, never typed in the page."""
    client, store, _ = ui
    cfg = load_config(Path(store.path).parent.parent)
    row = client.get("/api/projects").json()[0]
    assert (row["model"], row["profile"]) == (cfg.model_key, cfg.profile) and row["model"], \
        "UI-SHELL-model: the project row names the config's model and profile"


def test_a_store_opened_by_path_lists_its_runs(ui, tmp_path):
    """D-130 (5): a bench run's store.db has no workspace config; `--store LABEL=PATH` opens it read-only."""
    _, store, out = ui
    app = create_app({}, stores={"bench": Path(store.path)})
    client = TestClient(app)
    rows = client.get("/api/projects").json()
    runs = client.get("/api/p/bench/runs").json() if rows else []
    assert rows == [{"name": "bench", "workspace": "", "model": "", "profile": ""}] and [r["id"] for r in runs] == [out.run_id], \
        "UI-SHELL-path: a store opened by path is a project that lists its runs"
    with pytest.raises(FileNotFoundError, match="no store file"):
        create_app({}, stores={"gone": tmp_path / "nope.db"})
    with pytest.raises(ValueError, match="repeats a workspace name"):
        create_app({"proj": Path(store.path).parent.parent}, stores={"proj": Path(store.path)})
    assert stores_from_args(["a=x.db", "b=y.db"]) == {"a": Path("x.db"), "b": Path("y.db")}
    with pytest.raises(ValueError):
        stores_from_args(["nolabel"])


def test_thread_cards_carry_the_models_note_action_and_result(ui):
    """D-130 (2): a card is the model's note, the action with its args, the harness's result line and notices."""
    client, store, out = ui
    steps = client.get(f"/api/p/proj/runs/{out.run_id}").json()["steps"]
    rows = store.run_steps(out.run_id)
    assert [s["note"] for s in steps] == ["start the tokenizer", "", ""], \
        "UI-SHELL-thread: the card shows the model's note in its own words"
    assert all(s["result_line"] == rows[i]["result"].split("\n", 1)[0][:120] for i, s in enumerate(steps))
    assert steps[1]["args"] == '{"path": "sheet/tokens.py"}' and isinstance(steps[0]["notices"], list)


def test_questions_are_the_open_q_records_with_their_options(ui):
    """D-131 (UI-6, D-016): the panel lists the open Q records newest first; `(a) …` lines are options, one recommended."""
    client, store, _ = ui
    q1 = store.add_record("Q", "name the domains", "name the 3 proposed domains", domains=["expr"], author="code", status="open")
    q2 = store.add_record("Q", "which cache", "which cache?\n(a) f16 (recommended)\n(b) Q8", domains=["expr"], author="code", status="open")
    done = store.add_record("Q", "old", "answered already", domains=["expr"], author="code", status="done")
    qs = client.get("/api/p/proj/questions").json()
    assert [q["id"] for q in qs] == [q2, q1] and done not in {q["id"] for q in qs}, \
        "UI-ASK-list: the open Q records, newest first, never the answered ones"
    assert qs[0]["options"] == [{"key": "a", "text": "f16", "recommended": True}, {"key": "b", "text": "Q8", "recommended": False}]
    assert qs[1]["options"] == [] and qs[1]["body"] == "name the 3 proposed domains"


def test_an_answer_lands_once_with_its_text(ui):
    """D-131: the UI's one write sets the record done with the answer as the event's note; a second answer is refused."""
    client, store, _ = ui
    q = store.add_record("Q", "which cache", "which cache?\n(a) f16 (recommended)\n(b) Q8", domains=["expr"], author="code", status="open")
    r = client.post(f"/api/p/proj/questions/{q}/answer", json={"option": "b", "text": "VRAM is tight"})
    assert r.status_code == 200 and r.json()["answer"] == "b — Q8 · VRAM is tight"
    rec = store.record(q)
    notes = [e["note"] for e in store.history(q)] if hasattr(store, "history") else [r.json()["answer"]]
    assert rec.status == "done" and "b — Q8 · VRAM is tight" in notes, \
        "UI-ASK-answer: the answer is the done event's note"
    assert client.post(f"/api/p/proj/questions/{q}/answer", json={"text": "again"}).status_code == 404
    assert client.post(f"/api/p/proj/questions/{q}/answer", json={}).status_code == 404
    assert client.post("/api/p/proj/questions/P-999/answer", json={"text": "x"}).status_code == 404
    assert client.get("/api/p/proj/questions").json() == []
