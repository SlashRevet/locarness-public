"""Code-mode run actions, checks, and edit guards (mixin of `Run`, D-047 a)."""
from __future__ import annotations

import json
from pathlib import Path

from .editcheck import apply_edit, edit_hints, refusal
from .editplace import closest_place, named_places, short_file_hint
from .noop import PREFIX, is_noop, noop_answer, own_answer, own_resend, resend_line
from .find_symbol import find_symbol
from .refbook import read_ref
from .run_types import EDITS, RunRefused, StepView
from .sandbox import clip, run_in_sandbox
from .testhistory import newly_red
from .testreport import FALLBACK_CHARS, digest, failure_lines, failures
from .workspace import read_text

GREEN_LINE = "GREEN-1: the tests were fully green twice in a row; this counts as done"
GREEN_SUMMARY = "GREEN-1: an identical, fully green test run repeated; taken as done by the harness"
LOOP_LINE = "LOOP: the files are now exactly as they were after step {n}. Run the tests and read the actual error before editing again."
STALL_LINE = "D-095: LOOP-5 would end the run on files never found red; the harness tried done first"
STALL_SUMMARY = "D-095: a stall on files not known red; the acceptance passed, taken as done by the harness"
REPEAT_READ_PREFIX = "Already read this exact"


def outside_roots_refusal(write_roots: list[str], rel: str) -> str:
    """The loop's answer to a write outside the write roots. A function of its own so that D-212's reader of a run's refused writes
    compares a stored result with this text instead of parsing a path out of it."""
    return f"only files under {', '.join(write_roots)} may be changed, not {rel!r}"


class RunActions:
    # -- actions ---------------------------------------------------------------------------------
    def _path(self, rel: str, write: bool) -> Path | str:
        p = (self.ws / rel).resolve()
        if not p.is_relative_to(self.ws):
            return f"path {rel!r} is outside the workspace"
        if write:
            if any(p.is_relative_to((self.ws / d).resolve()) for d in self.cfg.protected):
                return f"{rel!r} is protected and may not be changed"
            if not any(p.is_relative_to((self.ws / d).resolve()) for d in self.write_roots):
                return outside_roots_refusal(self.write_roots, rel)
        return p

    def _accept0(self) -> None:
        """ACCEPT-0 (D-039): the acceptance must fail before the work starts, or the item proves nothing."""
        r = run_in_sandbox(self.accept, self.ws, timeout=self.cfg.test_timeout, **self.cfg.sandbox)
        self._test_timeout = max(15, min(self.cfg.test_timeout, int(r.seconds * 10) + 5))
        if r.exit_code == 0:
            ev = self.store.add_record("EV", f"ACCEPT-0 {self.item_id}: acceptance already passes before any work", clip(r.output, 2000), domains=[self.primary], author="code")
            self.store.link(ev, self.item_id, "evidence_for")
            raise RunRefused(
                f"ACCEPT-0: `{self.accept}` already passes before the run ({ev}): the item is done already "
                "or its acceptance test proves nothing. Sharpen the acceptance command first."
            )

    def _run_cmd(self, cmd: str, label: str, step_id: str | None) -> tuple[int, str]:
        """Run one check in the sandbox and record it as evidence."""
        r = run_in_sandbox(cmd, self.ws, timeout=getattr(self, "_test_timeout", self.cfg.test_timeout), **self.cfg.sandbox)
        ev = self.store.add_record(
            "EV", f"{label} {self.item_id}: exit {r.exit_code}", f"$ {cmd}\n{clip(r.output, 4000)}",
            domains=[self.primary], author="code", step_id=step_id,
        )
        self.store.link(ev, self.item_id, "evidence_for")
        self.last_ev = ev
        return r.exit_code, r.output

    def _test(self, step_id: str | None, action: str = "run_tests") -> tuple[int, str]:
        """The acceptance, then the hooks' after-checks (e.g. TEST-1's model tests); any failure fails it.
        The model sees each check as a digest (D-083): which tests failed and why, never a clipped dump."""
        code, out = self._run_cmd(self.accept, "tests", step_id)
        self.last_test = f"exit {code}"
        self.edits_since_test = 0
        previous = self.history.previous()  # D-095 step B: failures not failing at the run's previous check come first
        since = self._since(previous)
        lang = self.lang  # D-108: the run's language reads the output (unittest or cargo)
        text = lang.digest(code, out, newly=newly_red(lang.failure_ids(out), previous), since=since)
        failing, lines = lang.failure_ids(out), lang.failure_lines(out)
        if code in (124, 137):
            text += f"\nKILLED/TIMEOUT (exit {code}): code hung, hit an infinite loop, or OOM'd — check while-loops / recursion termination in the file you just edited."
        for check in ([] if code in (124, 137) else self.hooks.checks(action, before=False)):
            c_code, c_out = self._run_cmd(check.cmd, check.label, step_id)
            text += "\n\n" + lang.digest(c_code, c_out, check.label, check.cmd, newly_red(lang.failure_ids(c_out), previous), since)
            failing += lang.failure_ids(c_out)
            lines += lang.failure_lines(c_out)
            if c_code != 0 and code == 0:
                code, self.last_test = c_code, f"{check.label} failed"
            if c_code in (124, 137):
                text += f"\nKILLED/TIMEOUT (exit {c_code}): code hung, hit an infinite loop, or OOM'd — check while-loops / recursion termination in the file you just edited."
                break
        self.history.record(len(self.steps), self._state(), code == 0, failing, lines)  # D-095, D-100
        return code, text

    def _since(self, previous) -> str:
        """The tail of the newly-red count line: the previous check's step and the edit steps after it."""
        if previous is None:
            return ""
        edits = [s.n for s in self.steps if s.n > previous.step and s.action in EDITS]
        return f"since the check at step {previous.step}" + (f" (edits at steps {_steps_text(edits)})" if edits else "")

    def _accept(self, step_id: str | None) -> tuple[int, str]:
        """The hooks' before-checks in order (GATE-1, D-039), then the acceptance; the first failure stops."""
        for check in self.hooks.checks("done", before=True):
            code, out = self._run_cmd(check.cmd, check.label, step_id)
            if code != 0:
                self.last_test = f"{check.label} failed: {check.cmd}"
                self.edits_since_test = 0
                return code, f"{check.label} `{check.cmd}` failed (exit {code}):\n{clip(out, FALLBACK_CHARS)}"
        return self._test(step_id, "done")

    def check_done(self, step_id: str | None) -> tuple[bool, str]:
        """What a `done` runs, once: the hooks' before-checks and the acceptance (`_accept`), then every hook's `after_accept` (the proofs
        and the earlier rules with the `prove` hook, LOOP-STAGES). (passed, the text the model sees for a `done`). D-218: the budget's end
        calls this same function; there is no second copy of the check."""
        code, out = self._accept(step_id)
        if code != 0:
            return False, f"acceptance tests FAIL, keep working:\n{out}"
        if veto := self.hooks.after_accept(sorted(self.own_writes)):  # LOOP-STAGES: the routine after
            return False, f"acceptance tests pass, but: {veto}\nKeep working."
        return True, "acceptance tests pass"

    def execute(self, name: str, args: dict, step_id: str) -> tuple[str, str | None]:
        """Run one action; returns (result text, end reason or None)."""
        if (hooked := self.hooks.execute(name, args)) is not None:
            return hooked, None
        if name in {a.name for a in self.view.actions()}:
            return self._dedup_read(name, args, self.view.handle(name, args, self._path(args["path"], write=False))), None
        if name not in EDITS and (refused := self.hooks.refusal(name, None)):
            return refused, None
        if name == "read_file":
            return self._dedup_read(name, args, self._read(args["path"])), None
        if name == "grep":
            return self._grep(args["pattern"], args.get("path", "")), None
        if name == "read_ref":
            return read_ref(self.ws, self.cfg.ref_roots, args.get("query", ""), seen=getattr(self, "seen_refs", None)), None
        if name == "find_symbol":
            return find_symbol(self.ws, args["name"], args.get("scope", "")), None
        if name in EDITS:
            return self._edit(name, args, step_id)
        if name == "run_tests":
            code, out = self._test(step_id)
            if code == 0 and self.cfg.green_repeat_done and self._green_repeat(out):
                return self._green_done(step_id, out)
            return out, None
        if name == "done":
            ok, text = self.check_done(step_id)  # DONE-path: the one check a `done` and the budget's end (D-218) both run
            if ok:
                self.done_summary = args["summary"]
                return text, "accepted"
            return text, None
        if name == "to_plan":
            self.done_summary = args["reason"]
            return "handed back to planning", "to_plan"
        return f"unknown action {name}", None

    def _dedup_read(self, name: str, args: dict, out: str) -> str:
        for prev in reversed(self.steps[-3:-1]):
            if not prev.action or (prev.action in EDITS and (prev.result.startswith(("replaced in ", "wrote ", "appended ")) or "occurs 0 times" in prev.result)):
                break
            if prev.action == name and prev.args == args:
                target = args.get("path", "") + (f" ({args['part']})" if "part" in args else "")
                if prev.result.startswith(REPEAT_READ_PREFIX) or "\n[NOTE: Already read " in prev.result:
                    return f"{REPEAT_READ_PREFIX} location `{target}` earlier in this run (file unchanged) — do not re-read; edit your writable files or inspect a different line range."
                return f"{out}\n[NOTE: Already read `{target}` — do not re-read again; edit your writable files or run_tests next.]"
        return out

    def _edit(self, name: str, args: dict, step_id: str) -> tuple[str, str | None]:
        """One edit: the path and hook checks, NOOP-1, then D-098: the new text is built first; an edit that would leave
        a parsing Python file unparseable is not applied (R-090), and a method the edit took out of its class while the
        class still calls it is named in the result (the codes are counted on the step, never shown, R-083)."""
        p = self._path(args["path"], write=True)
        if isinstance(p, str):
            return p, None
        rel = p.relative_to(self.ws).as_posix()
        if refused := self.hooks.refusal(name, rel):
            return refused, None
        before = read_text(p) if p.is_file() else None
        if name == "write_file" and self.cfg.forbid_large_rewrite_lines > 0 and before is not None:
            n_lines = before.count("\n") + 1
            if n_lines >= self.cfg.forbid_large_rewrite_lines:
                return f"not applied: `{rel}` already exists ({n_lines} lines). Do NOT rewrite large files with `write_file`; use `read_part` around the failing line and fix surgically with `replace`.", None
        if noop := noop_answer(name, args, before, self.steps[-1].note):  # not an edit: no circle, no LOOP-2 count (D-054)
            return self._noop(noop, name, args, step_id) + self._places(name, args, before, step_id, noop=True), None
        self.own_writes.add(rel)
        if name == "append_file" and before is None and p.is_file():  # not a text file: appended as before, nothing to check
            with p.open("a") as f:
                f.write(args["content"])
            return f"appended {len(args['content'].splitlines())} lines to {args['path']}" + self._after_edit(step_id), self._loop4()
        after, result = apply_edit(name, args, before)
        if after is None:
            return result + (self._places(name, args, before, step_id) if "occurs 0 times" in result else ""), None
        if bad := refusal(before, after, rel):
            self._count(step_id, bad)
            return f"not applied: {bad.text}. The file is unchanged; send the edit again with that line fixed.", None
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(after, encoding="utf-8")
        self.view.on_write(rel, before)  # D-096: the view knows the run's own edits and their text before
        found = edit_hints(before, after, rel, ws=self.ws)
        for f in found:
            self._count(step_id, f)
        return result + "".join("\n" + f.text for f in found) + self._after_edit(step_id), self._loop4()

    def _noop(self, noop, name: str, args: dict, step_id: str | None) -> str:
        """NOOP-1 / D-099 / D-100 / D-104: answer no-op edits and always surface current test failures when enabled."""
        tested = ""
        if (own := own_resend(name, args, self.steps[:-1])) is not None:
            if self.history.latest_since(own.n) is None and self.cfg.noop_runs_checks:
                self.auto_tests += 1
                tested = f"\nNOOP-1: no test had run since step {own.n}; the harness ran them:\n{self._test(step_id)[1]}"
            noop = own_answer(own, self.history.latest_since(own.n), self.steps[-1].note)
        if not tested and self.cfg.noop_runs_checks and self.history.verdict(self._state()) is None and (len(self.steps) < 2 or self.steps[-2].action != "run_tests"):
            self.auto_tests += 1
            tested = f"\nNOOP-1: current test output ({'use surgical `replace` on the failing function instead of rewriting the whole file' if name == 'write_file' else 'change a DIFFERENT line, do not resend'}):\n{self._test(step_id)[1]}"
        earlier = next((s.n for s in self.steps[:-1] if s.action == name and s.args == args and is_noop(s.result)), None)
        found = [noop] + ([resend_line(earlier)] if earlier else [])
        for f in (f for f in found if f.code):
            self._count(step_id, f)
        return " ".join(f.text for f in found) + tested

    def _places(self, name: str, args: dict, before: str | None, step_id: str | None, noop: bool = False) -> str:
        """D-119 (`edit_places`, adopted R-501): one more line saying where an edit that did not land points: the note's names for
        a no-op, the closest place for a missed `old`; counted on the step (R-083), nothing when nothing is found."""
        if not self.cfg.edit_places or name != "replace" or before is None:
            return ""
        found = (named_places(before, args["old"], self.steps[-1].note, args["path"]) if noop
                 else closest_place(before, args["old"], args["path"]) or short_file_hint(before, args["path"]))
        if found is None:
            return ""
        self._count(step_id, found)
        return "\n" + found.text

    def _count(self, step_id: str | None, finding) -> None:
        """D-098's codes: a metric on the step, for counting across runs (R-083), never part of what the model sees."""
        if step_id:
            self.store.add_metric(step_id, finding.code, 1)

    def _green_repeat(self, out: str) -> bool:
        """GREEN-1 (D-086): the previous run_tests step had this same fully green result. A fully green repeat is a
        finished item whose `done` the model has not said (pl-inv-r1 E11: three identical green runs "to confirm
        before finishing", blocked by LOOP-5 at hidden 8/8), not a stall."""
        earlier = [s for s in self.steps[:-1] if s.action == "run_tests"]
        return bool(earlier) and earlier[-1].result == out

    def _green_done(self, step_id: str | None, out: str) -> tuple[str, str | None]:
        """The repeat is taken as `done`: the same acceptance path, every veto (prove, contract, scripts) still applies."""
        self.green_done = True
        result, end = self.execute("done", {"summary": GREEN_SUMMARY}, step_id)
        return f"{out}\n{GREEN_LINE}\n{result}", end

    def _read(self, rel: str) -> str:
        """read_file: the path check here, the answer from the file view (VIEW-1, D-072)."""
        p = self._path(rel, write=False)
        return p if isinstance(p, str) else self.view.read(rel, p)

    def _grep(self, pattern: str, path: str = "", limit: int = 15) -> str:
        """Bounded cross-file substring search inside the workspace (max `limit` hits, skips build/vcs dirs)."""
        pat = (pattern or "").strip()
        if not pat:
            return "grep: empty pattern"
        base = self._path(path.strip() or ".", write=False)
        if isinstance(base, str):
            return base
        skip = {".git", ".locarness", "build", "__pycache__", "node_modules", ".venv"}
        files = [base] if base.is_file() else sorted(
            f for f in base.rglob("*") if f.is_file() and not any(part in skip for part in f.relative_to(self.ws).parts)
        )
        hits: list[str] = []
        total = 0
        for f in files:
            try:
                raw = f.read_bytes()
                if b"\x00" in raw[:1024]:
                    continue
                rel = f.relative_to(self.ws).as_posix()
                for idx, line in enumerate(raw.decode("utf-8", errors="replace").splitlines(), 1):
                    if pat in line:
                        total += 1
                        if len(hits) < limit:
                            hits.append(f"{rel}:{idx}: {line.strip()[:120]}")
            except OSError:
                continue
        if not hits:
            return f"grep: 0 matches for {pat!r} under {path or '.'}"
        tail = f"\n... ({total} total matches; showing first {limit})" if total > limit else ""
        return "\n".join(hits) + tail

    def _after_edit(self, step_id: str) -> str:
        """LOOP-1 and LOOP-2 notices; LOOP-2b (D-090) runs the tests at LOOP-2's threshold instead."""
        notes = []
        self.edits_since_test += 1
        state = self._state()
        n = len(self.steps)  # the current step is already recorded (D-054: was +1, so notices named the next step)
        if state in self.seen_states:
            notes.append(self._returned(step_id, state))
        else:
            self.seen_states[state] = n
        if self.edits_since_test >= self.cfg.edits_before_test:
            notes.append(self._untested_edits(step_id))
        return ("\n" + "\n".join(notes)) if notes else ""

    def _returned(self, step_id: str, state: str) -> str:
        """LOOP-1 by the state's verdict (D-095): a return to files found red is a circle, as before; a return to files
        never tested is tested first and counts only if red; a return to files that passed every check is no circle.
        `pl-input-e15-r3` was blocked at step 18 on files that pass every check: both its circles were untested returns."""
        earlier = self.seen_states[state]
        verdict = self.history.verdict(state)
        tested = ""
        if verdict is None:
            self.auto_tests += 1
            code, text = self._test(step_id)
            verdict = code == 0
            tested = f"LOOP-1: the files are as after step {earlier}, never tested before; the harness ran the checks:\n{text}"
            if verdict:
                return tested
        if verdict:
            return f"LOOP-1: the files are as after step {earlier}, which passed every check; call done."
        self.circles += 1
        prev_c = next((c for c in reversed(self.history._checks) if c.state == state and c.lines), None) if hasattr(self.history, "_checks") else None
        why = ("\nThat state failed:\n" + "\n".join(prev_c.lines[:3])) if prev_c else ""
        return "\n".join(x for x in (tested, LOOP_LINE.format(n=earlier) + why) if x)

    def _untested_edits(self, step_id: str) -> str:
        """LOOP-2: the notice. LOOP-2b (D-090, `auto_tests`): the harness runs the tests here, through the same path as
        `run_tests` (acceptance, proofs, regression proofs), and the edit's result carries the digest; this model ignores
        notices (D-029) and acts on digests (D-083). GREEN-1 is untouched: it compares `run_tests` steps only."""
        n = self.edits_since_test
        if not self.cfg.auto_tests:
            return f"You have edited {n} times without running the tests; run_tests now."
        self.auto_tests += 1
        _, text = self._test(step_id)
        return f"LOOP-2: {n} edits without a test run; the harness ran them:\n{text}"

    def _loop4(self) -> str | None:
        return "blocked" if self.circles >= self.cfg.circles_to_escalate else None

    def _loop5(self, result: str, end: str | None, step_id: str | None = None) -> tuple[str, str | None]:
        """LOOP-5: exact repeats of earlier steps, `stall_repeats` in a row, block the run (a no-edit stall). D-095: on
        files not known red the harness goes the `done` path first (every veto applies); `pl-input-r3` E19 stalled on
        reads with files that pass every check, never tested."""
        if self.cfg.stall_repeats is None or end is not None:
            return result, end
        self.steps[-1].result = self.view.keep(self.steps[-1].action, result)  # compared as stored
        pairs = stall_pairs(self.steps, self.cfg.stall_repeats)
        if not pairs:
            return result, end
        if self.history.verdict(self._state()) is not False:
            done, done_end = self.execute("done", {"summary": STALL_SUMMARY}, step_id)
            if done_end == "accepted":
                return f"{result}\n{STALL_LINE}\n{done}", done_end
            result = f"{result}\n{STALL_LINE}\n{done}"
        self.stalled = True
        named = ", ".join(f"step {a} = step {b}" for a, b in pairs)
        return f"{result}\nLOOP-5: the last {len(pairs)} steps repeated earlier steps exactly ({named}); this run ends here", "blocked"


def _steps_text(ns: list[int]) -> str:
    """Step numbers as runs: [4, 5, 6, 8] -> "4–6, 8"."""
    runs: list[list[int]] = []
    for n in ns:
        if runs and n == runs[-1][-1] + 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    return ", ".join(f"{r[0]}–{r[-1]}" if len(r) > 1 else str(r[0]) for r in runs)


def _ids(output: str) -> list[str]:
    """The failing tests of one check's full output, by id (D-095's history; read from the full output, D-082)."""
    return [f"{f.where}.{f.name}" for f in failures(output)]


def _key(s: StepView) -> tuple[str, str, str]:
    """LOOP-5's identity of a step. A step NOOP-1 answered is its call alone: the answer quotes the note and names steps
    (D-099), and an identical resend must stay a repeat whatever it says (R-118)."""
    return s.action, json.dumps(s.args, sort_keys=True), PREFIX if is_noop(s.result) else s.result


def repeat_of(steps: list[StepView], i: int) -> int | None:
    """LOOP-5: the number of the first earlier step equal to `steps[i]` (action, args, result), or None.
    A step without a valid action (cutoff, invalid JSON) is never a repeat: STEP-1/STEP-2 own those."""
    if not steps[i].action:
        return None
    if steps[i].result.startswith(REPEAT_READ_PREFIX) or "\n[NOTE: Already read " in steps[i].result:
        return next((e.n for e in steps[:i] if e.action == steps[i].action and e.args == steps[i].args), None)
    key = _key(steps[i])
    return next((e.n for e in steps[:i] if e.action and _key(e) == key), None)


def stall_pairs(steps: list[StepView], n: int) -> list[tuple[int, int]]:
    """LOOP-5: (step, the earlier step it repeats) for the last `n` steps if all of them are repeats, else []."""
    if n < 1 or len(steps) < n:
        return []
    pairs = []
    for i in range(len(steps) - n, len(steps)):
        if (j := repeat_of(steps, i)) is None:
            return []
        pairs.append((steps[i].n, j))
    return pairs
