"""Deterministic, bidirectionally searchable decision log & anchor registry for `locarness-slice-mcp`.

Backed natively by Locarness's SQLite `Store` (`records`, `anchors`, `blocks`, `links`, FTS5)
and optionally cross-referenced with lightweight code-comment pointers (`D-003` or `[rom.1]`).
"""
from __future__ import annotations

import re
from pathlib import Path

from .config import load_config
from .store import Store, StoreError

_TOPIC_RE = re.compile(r"^[a-z][a-z0-9_]{0,15}$")
_DECISION_TAG_RE = re.compile(r"\b(D-\d{3,4})\b")
_ANCHOR_TAG_RE = re.compile(r"\[([a-z][a-z0-9_]{0,15}\.\d+)\]")
_SKIP_DIRS = {".git", ".locarness", "__pycache__", ".venv", "venv", "node_modules", "target", "dist", "build", "graphify-out", "_decision_graph"}
_SCAN_EXTS = {".py", ".c", ".h", ".cc", ".cpp", ".hpp", ".rs", ".js", ".ts", ".tsx", ".go", ".java", ".lua", ".sh", ".mk", ".toml"}


def _normalize_touch(ws: Path, raw: str) -> str:
    t = raw.strip()
    if t.startswith(("file:", "sym:", "commit:")):
        return t
    if (ws / t).exists() or "/" in t or "." in t:
        return f"file:{t.lstrip('./')}"
    return f"sym:{t}"


def _iter_code_files(ws: Path, only_files: list[str] | None = None) -> list[Path]:
    if only_files is not None:
        out: list[Path] = []
        for rel in only_files:
            p = ws / rel
            if p.is_file():
                out.append(p)
            elif p.is_dir():
                out.extend(f for f in sorted(p.rglob("*")) if f.is_file() and f.suffix.lower() in _SCAN_EXTS and not (_SKIP_DIRS & set(f.relative_to(ws).parts)))
        return out
    return [
        p for p in sorted(ws.rglob("*"))
        if p.is_file() and p.suffix.lower() in _SCAN_EXTS and not (_SKIP_DIRS & set(p.relative_to(ws).parts))
    ]


def scan_code_anchors(ws: Path, only_files: list[str] | None = None) -> dict[str, dict[str, list[dict]]]:
    """Deterministically scan workspace code files for `D-###` and `[topic.n]` comment pointers."""
    by_id: dict[str, list[dict]] = {}
    by_file: dict[str, list[dict]] = {}
    for p in _iter_code_files(ws, only_files):
        try:
            if p.stat().st_size > 500_000:
                continue
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = p.relative_to(ws).as_posix()
        for lineno, line in enumerate(lines, 1):
            hits = list(_DECISION_TAG_RE.findall(line)) + [f"[{a}]" for a in _ANCHOR_TAG_RE.findall(line)]
            if not hits:
                continue
            snippet = line.strip()[:140]
            for tag in dict.fromkeys(hits):
                by_id.setdefault(tag, []).append({"file": rel, "line": lineno, "text": snippet})
                by_file.setdefault(rel, []).append({"id": tag, "line": lineno, "text": snippet})
    return {"by_id": by_id, "by_file": by_file}


def _decision_card(store: Store, rid: str, code_by_id: dict[str, list[dict]]) -> dict:
    rec = store.record(rid)
    out_links = store.db.execute("SELECT to_id, type FROM links WHERE from_id = ?", (rid,)).fetchall()
    in_links = store.db.execute("SELECT from_id, type FROM links WHERE to_id = ?", (rid,)).fetchall()
    anchors, touches = [], []
    for row in out_links:
        to_id, ltype = row["to_id"], row["type"]
        if ltype == "worked_out_in" and to_id.startswith("#"):
            blk = store.block(int(to_id[1:]))
            anchors.append({"anchor": f"[{blk.anchor}]", "seq": blk.seq, "topic": blk.tag, "note": blk.text[:240]})
        elif ltype == "touches":
            touches.append(to_id)
    superseded_by = [r["from_id"] for r in in_links if r["type"] == "supersedes"]
    code_refs = list(code_by_id.get(rid, []))
    for a in anchors:
        code_refs.extend(code_by_id.get(a["anchor"], []))
    return {
        "id": rec.id, "status": rec.status, "title": rec.title, "body": rec.body,
        "domains": list(rec.domains), "anchors": anchors, "touches": sorted(touches),
        "supersedes": rec.supersedes, "superseded_by": superseded_by, "code_refs": code_refs,
    }


def _export_markdown(ws: Path, store: Store) -> None:
    """Mirror active/superseded decisions and anchors to `.locarness/DECISIONS.md` and `ANCHORS.md`."""
    d_lines = ["# Locarness Decisions", ""]
    for rec in store.records(kind="D"):
        card = _decision_card(store, rec.id, {})
        anc = ", ".join(a["anchor"] for a in card["anchors"]) or "—"
        tch = ", ".join(f"`{t}`" for t in card["touches"]) or "—"
        d_lines.append(f"## {rec.id} ({rec.status}) — {rec.title}")
        d_lines.append(f"_Topics:_ {', '.join(rec.domains) or '—'} · _Anchors:_ {anc} · _Touches:_ {tch}")
        if rec.supersedes:
            d_lines.append(f"_Supersedes:_ {rec.supersedes}")
        if rec.body:
            d_lines.extend(["", rec.body])
        d_lines.append("")
    (ws / ".locarness" / "DECISIONS.md").write_text("\n".join(d_lines), encoding="utf-8")

    a_lines = ["# Locarness Anchors", "", "| Anchor | Topic | Decisions | Note |", "|---|---|---|---|"]
    rows = store.db.execute("SELECT a.anchor, a.tag, a.seq, b.text FROM anchors a JOIN blocks b ON b.seq = a.seq ORDER BY a.seq").fetchall()
    for r in rows:
        dids = [x["from_id"] for x in store.db.execute("SELECT from_id FROM links WHERE to_id = ? AND type = 'worked_out_in'", (f"#{r['seq']}",)).fetchall()]
        note = r["text"].replace("\n", " ").replace("|", "\\|")[:140]
        a_lines.append(f"| `[{r['anchor']}]` | `{r['tag']}` | {', '.join(dids) or '—'} | {note} |")
    (ws / ".locarness" / "ANCHORS.md").write_text("\n".join(a_lines) + "\n", encoding="utf-8")


def log_decision(
    ws: Path,
    title: str,
    body: str,
    topic: str,
    *,
    touches: list[str] | None = None,
    anchor_note: str = "",
    supersedes: str = "",
    anchor: str = "",
) -> dict:
    """Deterministically allocate `D-###`, mint/link `[topic.n]` anchor, record touches, and refresh markdown mirrors."""
    tag = topic.strip().lower()
    if not _TOPIC_RE.match(tag):
        return {"ok": False, "error": f"invalid topic {topic!r}: must match ^[a-z][a-z0-9_]{{0,15}}$ (short permanent lowercase tag)"}
    if not title.strip():
        return {"ok": False, "error": "title must not be empty"}
    cfg = load_config(ws)
    store = Store(cfg.db_path)
    try:
        if not any(d["tag"] == tag for d in store.domains()):
            store.add_domain(tag, tag, kind="code")
        if anchor.strip():
            blks = store.resolve(anchor.strip())
            if not blks:
                return {"ok": False, "error": f"unknown anchor {anchor!r}"}
            blk = blks[0]
        else:
            note = anchor_note.strip() or f"{title.strip()}: {body.strip()}"[:500]
            blk = store.add_block(tag, note, author="user", important=True)
        if supersedes.strip():
            did = store.supersede(supersedes.strip(), title.strip(), body.strip(), domains=[tag], author="user")
        else:
            did = store.add_record("D", title.strip(), body.strip(), domains=[tag], status="active", author="user")
        store.link(did, f"#{blk.seq}", "worked_out_in")
        linked = []
        for raw in touches or ():
            norm = _normalize_touch(ws, raw)
            store.link(did, norm, "touches")
            linked.append(norm)
        _export_markdown(ws, store)
        return {
            "ok": True, "id": did, "anchor": f"[{blk.anchor}]", "topic": tag,
            "touches": linked, "pointer_hint": f"{did} [{blk.anchor}]",
        }
    except StoreError as e:
        return {"ok": False, "error": str(e)}
    finally:
        store.close()


def _decision_ids_for_file(store: Store, rel: str, code_index: dict[str, dict[str, list[dict]]]) -> set[str]:
    norm = rel.lstrip("./")
    dids = {r["from_id"] for r in store.db.execute("SELECT from_id FROM links WHERE to_id = ? AND type = 'touches'", (f"file:{norm}",)).fetchall()}
    for hit in code_index["by_file"].get(norm, []):
        tag = hit["id"]
        if tag.startswith("D-"):
            dids.add(tag)
        elif tag.startswith("[") and tag.endswith("]"):
            try:
                for blk in store.resolve(tag):
                    dids.update(r["from_id"] for r in store.db.execute("SELECT from_id FROM links WHERE to_id = ? AND type = 'worked_out_in'", (f"#{blk.seq}",)).fetchall())
            except StoreError:
                pass
    return dids


def _filter_decision_ids(
    store: Store, file: str, symbol: str, topic: str, query: str, code_idx: dict[str, dict[str, list[dict]]],
) -> set[str] | None:
    matched: set[str] | None = None
    if file.strip():
        matched = _decision_ids_for_file(store, file.strip().removeprefix("file:"), code_idx)
    if symbol.strip():
        sym_key = symbol.strip() if symbol.strip().startswith("sym:") else f"sym:{symbol.strip()}"
        sym_ids = {r["from_id"] for r in store.db.execute("SELECT from_id FROM links WHERE to_id = ? AND type = 'touches'", (sym_key,)).fetchall()}
        matched = sym_ids if matched is None else (matched & sym_ids)
    if query.strip():
        hits = store.search(query.strip(), domain=topic.strip().lower() or None, limit=20)
        q_ids = {h[0] for h in hits if h[0].startswith("D-")}
        for h_id, _ in hits:
            if not h_id.startswith("D-"):
                try:
                    for blk in store.resolve(h_id):
                        q_ids.update(r["from_id"] for r in store.db.execute("SELECT from_id FROM links WHERE to_id = ? AND type = 'worked_out_in'", (f"#{blk.seq}",)).fetchall())
                except StoreError:
                    pass
        matched = q_ids if matched is None else (matched & q_ids)
    return matched


def query_decisions(
    ws: Path,
    *,
    decision_id: str = "",
    anchor: str = "",
    file: str = "",
    symbol: str = "",
    topic: str = "",
    query: str = "",
    include_superseded: bool = False,
) -> dict:
    """Bidirectional deterministic lookup across `project.db` (records, anchors, links, FTS5) and live code-comment pointers."""
    cfg = load_config(ws)
    store = Store(cfg.db_path)
    try:
        code_idx = scan_code_anchors(ws)
        by_id = code_idx["by_id"]
        if decision_id.strip():
            try:
                return {"ok": True, "mode": "decision", "decision": _decision_card(store, decision_id.strip().upper(), by_id)}
            except StoreError as e:
                return {"ok": False, "error": str(e)}
        if anchor.strip():
            try:
                blks = store.resolve(anchor.strip())
            except StoreError as e:
                return {"ok": False, "error": str(e)}
            dids = [r["from_id"] for blk in blks for r in store.db.execute("SELECT from_id FROM links WHERE to_id = ? AND type = 'worked_out_in'", (f"#{blk.seq}",)).fetchall()]
            return {
                "ok": True, "mode": "anchor",
                "anchors": [{"anchor": f"[{b.anchor}]", "topic": b.tag, "note": b.text, "code_refs": by_id.get(f"[{b.anchor}]", [])} for b in blks],
                "decisions": [_decision_card(store, d, by_id) for d in dict.fromkeys(dids)],
            }
        matched_ids = _filter_decision_ids(store, file, symbol, topic, query, code_idx)
        all_recs = store.records(kind="D", domain=topic.strip().lower() or None)
        if matched_ids is not None:
            all_recs = [r for r in all_recs if r.id in matched_ids]
        if not include_superseded:
            all_recs = [r for r in all_recs if r.status != "superseded"]
        return {"ok": True, "mode": "query", "topics": sorted(d["tag"] for d in store.domains()), "count": len(all_recs), "decisions": [_decision_card(store, r.id, by_id) for r in all_recs]}
    finally:
        store.close()


def governing_decisions_for_files(ws: Path, paths: list[str], limit: int = 8) -> list[str]:
    """Compact 1-line active decisions governing `paths` (via DB `file:` links or live code-comment pointers)."""
    cfg = load_config(ws)
    if not cfg.db_path.is_file() or not paths:
        return []
    store = Store(cfg.db_path)
    try:
        code_idx = scan_code_anchors(ws, only_files=paths)
        dids: set[str] = set()
        for p in paths:
            dids.update(_decision_ids_for_file(store, p, code_idx))
        lines: list[str] = []
        for did in sorted(dids):
            try:
                rec = store.record(did)
            except StoreError:
                continue
            if rec.status != "active":
                continue
            card = _decision_card(store, did, {})
            anc = f" {card['anchors'][0]['anchor']}" if card["anchors"] else ""
            first_line = (rec.body.splitlines()[0] if rec.body else "").strip()[:140]
            tail = f" — {first_line}" if first_line else ""
            lines.append(f"{rec.id}{anc}: {rec.title}{tail}")
            if len(lines) >= limit:
                break
        return lines
    finally:
        store.close()
