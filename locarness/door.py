"""D-127 (R-575, R-577, R-581…R-583): goal 1's door, what Locarness gives Claude in a project it onboards.

The owner's first goal: Claude works in a codebase with its decisions, domains and names in view at the moment they apply,
not by grep and not by a tool it may forget to call (FOUNDATION §1). This repository gives Claude that through hooks made
for working on Locarness (D-093); this module is the same idea for any onboarded project, on the same library (one
library, two roots, N8): `governing.Lookup` reads a project's codified decision shims, the store's `decisions_touching`
its confirmed decisions where it has no shims (R-582), `find` its vocabulary. Context only, never a gate: every entry
point returns text or nothing, and the `lc` commands that call it exit 0 on any error (a blocking hook drops the message
it fired on). Claude reaches it through Claude Code hooks and `lc find` in the shell; no MCP for this door (R-577).
"""
from __future__ import annotations

import hashlib
import json
import re
import shlex
import tempfile
from pathlib import Path

from . import door_state, token_marks
from .find import decision_index, domains_named, find_answer, load_vocabulary
from .governing import Lookup

SHIMS = Path("_decision_graph") / "decisions"
STORE = Path(".locarness") / "project.db"
DOMAINS = Path(".locarness") / "DOMAINS.toml"
MAX_DECISIONS = 8  # decisions named per file; the rest counted
TITLE_CHARS = 100
GROUP_CHARS = 240
EDITS = ("Read", "Edit", "Write", "MultiEdit")
SEARCHES = ("Grep", "Glob")
SHELLS = ("Bash", "mcp__terminal__run_in_terminal")
GREPS = ("grep", "egrep", "rg")
READERS = ("cat", "sed", "head", "tail", "less", "nl", "wc", "awk", "bat")
_NAME = re.compile(r"^[A-Za-z_][\w.]*$")
_VAR = re.compile(r"\$\{(\w+)\}|\$(\w+)")
_ASSIGN = re.compile(r"^[A-Za-z_]\w*=")
_PATHLIKE = re.compile(r"/|\.\w+$")
MAX_FIND = 3  # names answered per tool call (R-590)
_ALTERNATION = re.compile(r"\\\||\|")
_HEAD = re.compile(r"^(?:\^|\\b|(?:pub\s+)?(?:async\s+)?(?:def|class|fn|struct|enum|trait|impl)\s+)+")
_TAIL = re.compile(r"(?:\\s\*|\\s\+|\\b|\\\(|\(|=|:|\$|\s)$")
_OPTIONS_WITH_VALUE = {"-f", "-A", "-B", "-C", "-m", "--max-count", "-g", "--glob", "-t", "--type", "-T", "--type-not"}


def session_start(root: Path) -> str:
    """The short register at a session's start: what the project holds and how Claude reaches it."""
    terms, built = load_vocabulary(root)
    shims = len(list((root / SHIMS).glob("d_*.py"))) if (root / SHIMS).is_dir() else 0
    source = f"{shims} codified decisions" if shims else _store_decisions_said(root)  # DOOR-start
    domains = len(re.findall(r"^\[\[domain\]\]", (root / DOMAINS).read_text(encoding="utf-8"), re.M)) if (root / DOMAINS).is_file() else 0
    named = "domains" if domains_named(root) else "proposed domains, not named yet (answers leave them out)"
    vocab = f"a vocabulary of {len(terms)} names (written {built})" if terms else "no vocabulary yet (`lc start --initial` builds it)"
    return (f"[LOCARNESS] {root.name}: {domains} {named}, {source}, {vocab}. Before a read or edit the file's decisions "
            "arrive here; `lc find NAME` answers where a name is defined (file:lines, domain, decisions), use it instead of "
            "grep for a name.")


def pre_tool_use(data: dict, root: Path, seen: set[str]) -> str:
    """The lines for one tool call: a file's governing decisions before it is read or edited (once per file), and `find`'s
    answer before a grep for a known name (once per name), from the Read/Edit/Write and Grep/Glob tools and from Bash
    commands (R-587: a session that searches with `grep` in Bash never calls the Grep tool); each path answered for the
    project it belongs to (the nearest folder above it with a `.locarness/`, R-587); marks what it said in `seen`."""
    tool, args = data.get("tool_name", ""), data.get("tool_input") or {}
    cwd = Path(data.get("cwd") or root)
    files: list[Path] = []
    names: list[tuple[str, Path, tuple[Path, ...]]] = []
    if tool in EDITS and args.get("file_path"):
        files.append(_absolute(args["file_path"], cwd))
    if tool in SEARCHES and args.get("pattern"):
        base = _absolute(args["path"], cwd) if args.get("path") else cwd
        names += [(n, base, (base,) if args.get("path") else ()) for n in pattern_names(args["pattern"])]
        if tool == "Grep" and base.is_file():
            files.append(base)  # DOOR-grep-tool-file: the Grep tool's `path` naming a file reads that file, as a `grep` argument does
    if tool in SHELLS:
        f, n = bash_subjects(args.get("command") or "", cwd)
        files, names = files + f, names + n
    lines = [line for p in files for line in _file_line(p, root, seen)]
    found = 0
    for name, base, scope in names:
        if found >= MAX_FIND:
            break
        answer = _find_line(name, base, root, seen, scope)
        found += bool(answer)
        lines += answer
    return "\n".join(lines)


def pattern_names(pattern: str) -> list[str]:
    """The names a grep pattern searches for: the whole pattern when it is a plain name, else each alternative of an
    alternation (`a\\s*=\\|b(` → `a`, `b`) with simple regex heads and tails stripped (R-590); a part that is still a
    regex is left out."""
    out: list[str] = []
    for part in _ALTERNATION.split(pattern.strip()):
        part = _HEAD.sub("", part.strip())
        while (cut := _TAIL.sub("", part)) != part:
            part = cut
        if _NAME.match(part) and part not in out:  # DOOR-alternation: each named alternative is a name searched for
            out.append(part)
    return out


def _file_line(path: Path, root: Path, seen: set[str]) -> list[str]:
    proj = project_root(path) or (root if path.is_relative_to(root) else None)
    if proj is None:
        return []
    rel = path.relative_to(proj).as_posix()
    if f"{proj}:{rel}" in seen:
        return []
    seen.add(f"{proj}:{rel}")
    found = decisions_for(proj, rel)
    if found:  # DOOR-file: the file's decisions before Claude reads or edits it
        return [_describe(rel if proj == root else f"{proj.name}/{rel}", found)]
    return []


def _find_line(name: str, base: Path, root: Path, seen: set[str], scope: tuple[Path, ...] = ()) -> list[str]:
    """`find`'s answer for a name a grep searched for, from the grep's project; R-592: fields are left out (a common word
    names a field somewhere), and a grep that names paths gets only the definitions under them."""
    proj = project_root(base) or root  # DOOR-root: a grep answered for the project it runs in
    if f"{proj}:find:{name}" in seen:
        return []
    seen.add(f"{proj}:find:{name}")
    terms, built = load_vocabulary(proj)
    terms = [t for t in terms if t.get("kind") != "field" and _in_scope(proj / t["file"], scope)]  # DOOR-scope: no fields, the grep's own paths
    if terms and not (answer := find_answer(terms, built, decision_index(proj), name)).startswith("no "):
        return ["[FIND] " + answer + "\n(`lc find NAME` answers this without a grep)"]  # DOOR-grep: a known name, found
    return []


def project_root(path: Path) -> Path | None:
    """The nearest folder at or above `path` that Locarness onboarded (it holds a `.locarness/`); None when there is none."""
    for d in [path, *path.parents]:
        if (d / ".locarness").is_dir():
            return d
    return None


def bash_subjects(command: str, cwd: Path) -> tuple[list[Path], list[tuple[str, Path, tuple[Path, ...]]]]:
    """The files a shell command reads (`cat`, `sed`, `head`, … with an existing file argument) and the names it greps for
    (`grep`, `rg`, `git grep` with a plain name as the pattern), following `cd DIR` and `VAR=value` within the command."""
    files: list[Path] = []
    names: list[tuple[str, Path, tuple[Path, ...]]] = []
    base, env = cwd, {}
    for seg, piped in _segments(command):  # DOOR-quotes: separators inside quotes (a pattern's `\|`) split nothing
        tokens = [_VAR.sub(lambda m: env.get(m.group(1) or m.group(2), m.group(0)), tok) for tok in seg]
        while tokens and _ASSIGN.match(tokens[0]):
            key, _, value = tokens.pop(0).partition("=")
            env[key] = value
        if not tokens:
            continue
        cmd, rest = Path(tokens[0]).name, tokens[1:]
        if cmd == "git" and rest[:1] == ["grep"]:
            cmd, rest = "grep", rest[1:]
        if cmd == "cd" and rest:
            base = _absolute(rest[0], base)
        elif cmd in GREPS and (pattern := _grep_pattern(rest)):
            scope = _grep_paths(rest, base)
            if piped and not scope:
                continue  # DOOR-piped: a grep that filters another command's output searches no code; its pattern is not a name to look up
            names += [(n, base, scope) for n in pattern_names(pattern)]  # DOOR-bash: a grep in Bash for a name
            files += [p for p in scope if p.is_file()]  # DOOR-grep-file: a file given to grep is read, as `cat` reads it; a folder is not
        elif cmd in READERS:
            files += [p for tok in rest if not tok.startswith("-") and _PATHLIKE.search(tok) and (p := _absolute(tok, base)).is_file()]
    return files, names


def _segments(command: str) -> list[tuple[list[str], bool]]:
    """The command's simple commands as (token list, fed by a pipe), split at `;`, `&&`, `||`, `|` and `&` outside quotes; [] if the
    command does not lex (an unclosed quote). A segment is fed by a pipe when the operator before it is `|` (`||` is not one)."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    try:
        tokens = list(lexer)
    except ValueError:
        return []
    out, cur, piped = [], [], False
    for tok in tokens:
        if tok and set(tok) <= set(";&|"):
            out.append((cur, piped))
            cur, piped = [], tok in ("|", "|&")
        else:
            cur.append(tok)
    return [(s, p) for s, p in out + [(cur, piped)] if s]


def _in_scope(path: Path, scope: tuple[Path, ...]) -> bool:
    return not scope or any(path == s or path.is_relative_to(s) for s in scope)


def _grep_paths(args: list[str], base: Path) -> tuple[Path, ...]:
    """The paths a grep-like command searches: its arguments after the pattern that are not options."""
    pattern, rest, skip = _grep_pattern(args), [], False
    seen_pattern = False
    for i, a in enumerate(args):
        if skip:
            skip = False
            continue
        if a == "-e" or a in _OPTIONS_WITH_VALUE:
            skip = True
            seen_pattern = seen_pattern or a == "-e"
            continue
        if a.startswith("-") and a != "--":
            continue
        if a == "--":
            continue
        if not seen_pattern and a == pattern:
            seen_pattern = True
            continue
        rest.append(_absolute(a, base))
    return tuple(p for p in rest if p.exists())


def _grep_pattern(args: list[str]) -> str:
    """The pattern argument of a grep-like command: after `-e`, else the first argument that is not an option."""
    skip = False
    for i, a in enumerate(args):
        if skip:
            skip = False
            continue
        if a == "-e" and i + 1 < len(args):
            return args[i + 1]
        if a in _OPTIONS_WITH_VALUE:
            skip = True
        elif not a.startswith("-"):
            return a
    return ""


def _absolute(path: str, base: Path) -> Path:
    p = Path(path).expanduser()
    return (p if p.is_absolute() else base / p).resolve()


def decisions_for(root: Path, rel: str) -> list[tuple[str, str]]:
    """(id, title) of the decisions governing a file: the project's codified shims where it has them, else the store's
    confirmed decisions that touch it (R-582)."""
    if (root / SHIMS).is_dir():
        return [(g.decision, g.title) for g in Lookup(root).for_path(rel)]
    if not (root / STORE).is_file():
        return []
    from .store import Store

    store = Store(root / STORE)
    return [(rid, _with_source(store.record(rid), rel)) for rid in store.decisions_touching([rel])]


def _with_source(rec, rel: str) -> str:
    """D-216 part 4: a decision the initial run recovered says where it came from, `[test] pinned by 4 tests: …` (R-062); a record the
    project's owner wrote into the store itself has no source head and is as it was. R-865: a test group named at a source file it only
    uses says where its tests are: `[test] pinned from tests/viewer.rs by 6 tests: …`."""
    from .onboard.reconcile import parse_head
    head = parse_head(rec.body)
    if not head:
        return rec.title
    title = rec.title
    if head[0] == "test" and head[1] != rel and title.startswith("pinned by "):  # DOOR-from: the group's own file says "by", a file it uses says "from"
        title = f"pinned from {head[1]} by " + title[len("pinned by "):]
    return f"[{head[0]}] {title}"


MATCHER = "|".join((*EDITS, *SEARCHES, *SHELLS))  # MATCHER-all: every tool pre_tool_use reads reaches it (Bash was missing, R-587)
TOKEN_MATCHER = token_marks.MATCHER
MARK = " hook "  # every command the door installs runs `lc hook EVENT`; uninstall removes exactly these


def hooks_block(lc: str) -> dict:
    """The `hooks` entries for a project's `.claude/settings.json`: `lc` (an absolute path) run in the project."""
    def cmd(event: str) -> list[dict]:
        return [{"type": "command", "command": f'cd "$CLAUDE_PROJECT_DIR" && LOCARNESS_WORKSPACE="$CLAUDE_PROJECT_DIR" {lc} hook {event}'}]
    return {"SessionStart": [{"hooks": cmd("session-start")}], "PreToolUse": [{"matcher": MATCHER, "hooks": cmd("pre-tool-use")}],
            "PostToolUse": [{"matcher": TOKEN_MATCHER, "hooks": cmd("post-tool-use")}]}  # D-220 part 2: the token marks, after Locarness's own MCP tools (any server name)


def with_hooks(settings: dict, lc: str) -> dict:
    """`settings` with the door's hooks added once (an earlier install replaced), every other hook kept."""
    out = without_hooks(settings)
    hooks = out.setdefault("hooks", {})
    for event, entries in hooks_block(lc).items():
        hooks.setdefault(event, []).extend(entries)  # INSTALL-merge: the project's own hooks stay
    return out


def without_hooks(settings: dict) -> dict:
    """`settings` without the door's hooks (entries whose command runs `lc hook`); nothing else touched."""
    out = {k: v for k, v in settings.items() if k != "hooks"}
    kept = {}
    for event, entries in (settings.get("hooks") or {}).items():
        rest = [e for e in entries if not any(_ours(h) for h in e.get("hooks", []))]
        if rest:
            kept[event] = rest
    if kept:
        out["hooks"] = kept
    return out


SETTINGS = Path(".claude") / "settings.json"
PURPOSE = {"session-start": "a short register of this project: its domains, its decisions, and `lc find`",
           "post-tool-use": "after one of Locarness's own MCP tools (add_item, start_run, run_status, get_diff, close_review; whatever the server is called in the config), a mark of the session's token usage, numbers only, read from its transcript (D-220)",
           "pre-tool-use": "the decisions that govern the file Claude is about to touch (once per file per session), and where a searched name is defined"}
TOOL_GROUPS = ((EDITS, "read or edit a file"), (SEARCHES, "search"), (SHELLS, "run a shell command"))


def installed_events(settings: dict) -> set[str]:
    """The events whose hooks include one of the door's (an entry running `lc hook`)."""
    return {event for event, entries in (settings.get("hooks") or {}).items() if any(_ours(h) for e in entries for h in e.get("hooks", []))}


def describe_hooks() -> list[str]:
    """The door's hooks in plain words, derived from `hooks_block`: the event, the tools its matcher names (grouped by what they do), and what
    the hook adds. The hook's own name is the argument of the command it runs."""
    lines = []
    for event, entries in hooks_block("lc").items():
        for e in entries:
            name = e["hooks"][0]["command"].rsplit(" ", 1)[-1]
            if event == "PostToolUse":
                lines.append(f"  - {event} (after Locarness's own MCP tools: {', '.join(token_marks.TOOLS)}): {PURPOSE[name]}")
                continue
            tools = e.get("matcher", "").split("|") if e.get("matcher") else []
            used = "; ".join(f"{', '.join(t for t in group if t in tools)} to {words}" for group, words in TOOL_GROUPS if any(t in tools for t in group))
            lines.append(f"  - {event} " + (f"(before Claude uses a tool: {used})" if tools else "(when a session starts)") + f": {PURPOSE[name]}")
    return lines


def closing_lines(root: Path) -> list[str]:
    """D-127 step 6 (R-838, FOUNDATION §8 point 1): the end of the initial run, goal 1's door. Reads `.claude/settings.json` and never writes
    it: writing stays the owner's word per project (R-581). The door's hooks and the commands for them when they are not installed here
    yet; one line and the way back when they are."""
    path = root / SETTINGS
    try:
        settings = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, json.JSONDecodeError) as e:
        return [f"The door for Claude Code (D-127): {SETTINGS} cannot be read ({e}); fix it, then `lc hooks install` shows what would be written."]
    state, missing = door_state.install_state(installed_events(settings), set(hooks_block("lc")))
    if state == "older":
        return [door_state.older_line(missing)]
    if state == "current":
        return [f"The door for Claude Code (D-127) is installed in {SETTINGS}; `lc hooks uninstall --write` removes exactly its hooks."]
    return ["The door for Claude Code (D-127): hooks that put this project's decisions in front of Claude where they apply. Not in this project yet; they are:",
            *describe_hooks(),
            f"Show {SETTINGS} as it would become:   lc hooks install",
            "Write it (your word, per project):     lc hooks install --write",
            "The initial run itself writes only .locarness/ and graphify-out/."]


def _ours(hook: dict) -> bool:
    command = hook.get("command", "")
    return "LOCARNESS_WORKSPACE=" in command and f"lc{MARK}" in command


def seen_file(key: str) -> Path:
    """Where one session's said-once marks live (keyed on its transcript)."""
    return Path(tempfile.gettempdir()) / f"locarness_door_{hashlib.sha1(key.encode('utf-8', 'replace')).hexdigest()[:12]}.txt"


def _describe(path: str, found: list[tuple[str, str]]) -> str:
    parts = [f"{d} · {_cut(t)}" if t else d for d, t in found[:MAX_DECISIONS]]
    more = f"; +{len(found) - MAX_DECISIONS} more: {', '.join(d for d, _ in found[MAX_DECISIONS:])}" if len(found) > MAX_DECISIONS else ""
    return f"[DECISIONS for {path}] " + "; ".join(parts) + more


def _cut(text: str) -> str:
    limit = GROUP_CHARS if text.startswith("[test] pinned ") else TITLE_CHARS  # D-216: a test group names its tests, up to this many characters
    return text if len(text) <= limit else text[:limit - 1] + "…"


CONFIRM_HINT = "`lc candidates` lists them by group, `lc candidates confirm --source test --write` answers a group, `lc status D-### active|rejected` one"


def _store_decisions_said(root: Path) -> str:
    """What is true of the store's decisions (R-061): the confirmed ones, which the door names before a read (`Store.nameable_decisions`,
    the set `decisions_for` reads), and the open candidates, which it never names until the owner confirms them (DOOR-start-open)."""
    confirmed, candidates = _store_counts(root)
    have = f"{confirmed} confirmed decision{'s' * (confirmed != 1)} in the store" if confirmed else "no confirmed decisions in the store"
    return have + (f", {candidates} candidate{'s' * (candidates != 1)} still to confirm ({CONFIRM_HINT}; "
                   f"{'none is' if candidates == 1 else 'none are'} shown until then)" if candidates else "")


def _store_counts(root: Path) -> tuple[int, int]:
    if not (root / STORE).is_file():
        return 0, 0
    from .store import Store

    store = Store(root / STORE)
    return store.nameable_decisions(), store.open_candidates()


__all__ = ["bash_subjects", "decisions_for", "pattern_names", "hooks_block", "project_root", "pre_tool_use", "seen_file", "session_start", "with_hooks", "without_hooks"]
