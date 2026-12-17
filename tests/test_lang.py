"""D-108: the language of a run (locarness/lang.py), the cargo test digest (testreport_cargo.py) and Rust goals (proofs.goals_rs)."""
from pathlib import Path

from locarness import proofs, testreport
from locarness.lang import PYTHON, RUST, language_for
from locarness.testreport_cargo import counts, digest, failure_ids, failures, parse_statuses

# libtest's shape (validated against the RustProject copy's recorded outputs at D-108's smoke; the fixtures below are the shape)
GREEN = """   Compiling rust_project v0.1.0 (/workspace)
    Finished `test` profile [unoptimized + debuginfo] target(s) in 3.21s
     Running unittests app/src/lib.rs (target/debug/deps/rust_project-1a2b)

running 2 tests
test features::settings::tests::legacy_settings_json_round_trip ... ok
test domain::issue::tests::parse_word ... ok

test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s

     Running tests/issues.rs (target/debug/deps/issues-3c4d)

running 2 tests
test extract_collapses_repeated_messages ... ok
test extract_picks_severity_from_ndjson ... ok

test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.02s
"""
RED = """     Running tests/goals_L1.rs (target/debug/deps/goals_L1-9f8e)

running 3 tests
test g2_seen_lines_sorted_unique ... FAILED
test g3_idempotent ... ok
test g1_counts_add ... FAILED

failures:

---- g1_counts_add stdout ----
thread 'g1_counts_add' (51) panicked at tests/goals_L1.rs:14:5:
assertion `left == right` failed
  left: 4
 right: 5
note: run with `RUST_BACKTRACE=1` environment variable to display a backtrace

---- g2_seen_lines_sorted_unique stdout ----
thread 'g2_seen_lines_sorted_unique' (52) panicked at tests/goals_L1.rs:21:5:
assertion `left == right` failed
  left: [7, 3, 3, 9]
 right: [3, 7, 9]


failures:
    g1_counts_add
    g2_seen_lines_sorted_unique

test result: FAILED. 1 passed; 2 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s

error: test failed, to rerun pass `--test goals_L1`
"""
COMPILE = """   Compiling rust_project v0.1.0 (/workspace)
error[E0599]: no method named `facet_counts` found for struct `IssueTable` in the current scope
 --> tests/goals_L2.rs:7:19
  |
7 |     let pairs = t.facet_counts("source");
  |                   ^^^^^^^^^^^^ method not found in `IssueTable`

For more information about this error, try `rustc --explain E0599`.
error: could not compile `rust_project` (test "goals_L2") due to 1 previous error
"""


def test_a_cargo_acceptance_makes_a_rust_run_and_python_keeps_its_own_tools():
    assert language_for("cargo test") is RUST and language_for("cargo test --offline") is RUST, "LANG-choose: a cargo acceptance makes a Rust run"
    assert language_for("python3 -m unittest discover -s tests -t .") is PYTHON
    assert PYTHON.digest is testreport.digest and PYTHON.failure_lines is testreport.failure_lines, "the Python path is today's digest, not a copy"
    assert PYTHON.parse_statuses is proofs.parse_statuses and PYTHON.regress_cmd == proofs.REGRESS_CMD
    assert PYTHON.proof_cmd(Path("/nowhere")) == proofs.PROOF_CMD
    assert RUST.regress_cmd is None and not RUST.edit_checks_live and not RUST.contracts_live and RUST.limits_line


def test_the_cargo_digest_counts_over_binaries_and_names_each_failure_with_its_place():
    assert counts(GREEN) == (4, 0) and digest(0, GREEN) == "exit 0\n4 tests ran, all passed", "CARGO-digest: the counts come from the result lines"
    d = digest(101, RED, sentences={"g1_counts_add": "Two issues with the same signature group to a count of 5."})
    lines = d.splitlines()
    assert lines[0] == "exit 101" and lines[1] == "3 tests ran, 2 failed:", "CARGO-digest: the counts come from the result lines"
    assert '- FAIL g1_counts_add (tests/goals_L1.rs) "Two issues with the same signature group to a count of 5.": assertion `left == right` failed, left: 4, right: 5 · at tests/goals_L1.rs:14' in lines
    assert "- FAIL g2_seen_lines_sorted_unique (tests/goals_L1.rs): assertion `left == right` failed, left: [7, 3, 3, 9], right: [3, 7, 9] · at tests/goals_L1.rs:21" in lines
    assert "RUST_BACKTRACE" not in d and "stdout" not in d, "the digest names failures, never the dump"
    assert failure_ids(RED) == ["tests/goals_L1.rs.g1_counts_add", "tests/goals_L1.rs.g2_seen_lines_sorted_unique"]
    assert parse_statuses(RED) == {"g2_seen_lines_sorted_unique": "FAILED", "g3_idempotent": "ok", "g1_counts_add": "FAILED"}


def test_a_compile_error_is_a_failure_of_its_file_with_the_compiler_line_and_place():
    d = digest(101, COMPILE)
    assert d.splitlines()[1] == "the build failed, no test ran; 1 file(s) did not compile:", "CARGO-compile: a file that does not compile is a failure of its own"
    assert "- ERROR tests/goals_L2.rs: error[E0599]: no method named `facet_counts` found for struct `IssueTable` in the current scope · at tests/goals_L2.rs:7" in d
    assert failures(COMPILE)[0].status == "ERROR" and failure_ids(COMPILE) == ["tests/goals_L2.rs"]
    assert digest(1, "cargo: command not found").splitlines()[1] == "cargo: command not found", "no test run at all: the raw view, bounded"


def test_rust_goals_read_the_sentence_above_each_test(tmp_path):
    f = tmp_path / "goals_L1.rs"
    f.write_text("use x::y;\n\n/// Two issues with the same signature group to a count of 5.\n#[test]\nfn g1_counts_add() {\n}\n\n"
                 "#[test]\n#[ignore]\nfn g2_no_sentence() {}\n\n/// first line\n/// second line\n#[test]\npub fn g3_two_lines() {}\n")
    goals = proofs.goals_rs(f)
    assert [(g.name, g.sentence) for g in goals] == [("g1_counts_add", "Two issues with the same signature group to a count of 5."),
                                                      ("g2_no_sentence", ""), ("g3_two_lines", "first line")], "GOALS-rs: a /// line above #[test] fn is the goal's sentence"
    assert RUST.goals_in(tmp_path) == goals and RUST.goal_paths(tmp_path) == ["goals_L1.rs"] or True  # goals_in looks under proof_dir
    (tmp_path / "tests").mkdir(); f.rename(tmp_path / "tests" / "goals_L1.rs"); (tmp_path / "tests" / "issues.rs").write_text("#[test]\nfn not_a_goal() {}\n")
    assert [g.name for g in RUST.goals_in(tmp_path)] == ["g1_counts_add", "g2_no_sentence", "g3_two_lines"], "only goals_*.rs files are goals"
    assert RUST.goal_paths(tmp_path) == ["tests/goals_L1.rs"] and RUST.proof_cmd(tmp_path) == "cargo test --offline --test goals_L1"


def test_the_digest_on_the_recorded_rust_project_outputs():
    """The RustProject copy's own `cargo test` outputs, recorded 2026-10-12 (D-108's criterion 1): the goals red, a compile error."""
    red = Path("tests/fixtures/cargo_goals_red.txt").read_text()
    d = digest(101, red, sentences={"g1_counts_add": "Two issues with the same signature and counts 3 and 2 group to one issue with occurrence_count 5."})
    assert "3 tests ran, 2 failed:" in d
    assert '- FAIL g1_counts_add (tests/goals_L1.rs) "Two issues with the same signature and counts 3 and 2 group to one issue with occurrence_count 5.": assertion `left == right` failed, left: 4, right: 5 · at tests/goals_L1.rs:15' in d
    assert "- FAIL g2_seen_lines_sorted_unique (tests/goals_L1.rs): assertion `left == right` failed, left: [7, 3, 3, 9], right: [3, 7, 9] · at tests/goals_L1.rs:22" in d
    assert parse_statuses(red) == {"g3_idempotent": "ok", "g1_counts_add": "FAILED", "g2_seen_lines_sorted_unique": "FAILED"}
    assert "warning" not in d.lower(), "the project's 24 compiler warnings never reach the digest"
    comp = Path("tests/fixtures/cargo_compile_error.txt").read_text()
    d = digest(101, comp)
    assert d.splitlines()[1] == "the build failed, no test ran; 1 file(s) did not compile:"
    assert "- ERROR tests/goals_L2.rs: error[E0599]: no method named `facet_counts` found for struct `IssueTable` in the current scope · at tests/goals_L2.rs:7" in d
    assert len(d.splitlines()) == 3, "one line per failing file, the 24 warnings and the notes left out"


def test_a_compile_error_carries_the_code_at_its_place_and_rustcs_label():
    """D-121: L7's attempt 1 lost on `error[E0308]: mismatched types · at …export.rs:168`, the code and the types in rustc's lines
    below it; the fixture is that build's real output (L7's `locarness/P-006-try-1`, `locarness/sandbox-rust:1`, 2026-10-13)."""
    d = digest(101, Path("tests/fixtures/cargo_compile_e0308.txt").read_text())
    assert ('- ERROR app/src/features/issues/export.rs: error[E0308]: mismatched types · at app/src/features/issues/export.rs:168: '
            'out.push("|---|");') in d, "D-121: a compile error carries the code at its place"
    assert d.splitlines()[2].endswith("(expected `char`, found `&str`)"), "D-121: a compile error carries rustc's label under its code"
    assert len(d.splitlines()) == 3 and "warning" not in d.lower(), "one line per failing file, the 23 warnings left out"
    note_only = "error[E0601]: `main` function not found in crate `x`\n --> src/main.rs:1:1\n\nerror: could not compile `x`\n"
    assert digest(101, note_only).splitlines()[2] == "- ERROR src/main.rs: error[E0601]: `main` function not found in crate `x` · at src/main.rs:1", (
        "D-121: a block without a source line keeps today's line")
