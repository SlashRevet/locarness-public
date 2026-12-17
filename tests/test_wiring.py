"""WIRING-1 (D-093 S6, R-012): the END-TO-END corner's derivable slice, from D-088's miss.

A store-true `--regression-proofs` flag once overrode the adopted `BenchOptions` default, and a screening ran without
regression proofs: the class was right, a consumer (the CLI) was not wired. Two checks keep that class closed: every CLI
default equals the dataclass default it feeds, and every `RunConfig` / `BenchOptions` field is read somewhere outside its
own class (a field nothing reads is a mechanism that cannot fire).
"""
import re
from dataclasses import fields
from pathlib import Path

from bench.run import build_parser
from bench.runner import BenchOptions
from locarness.run_types import RunConfig

ROOT = Path(__file__).resolve().parents[1]
CLI_TO_FIELD = {"budget": "budget", "budget_per_goal": "budget_per_goal", "regression_proofs": "regression_proofs",
                "role": "role", "context": "context_tokens", "max_output": "max_output_tokens", "restarts": "restarts", "profiles": "profiles",
                "escalation": "escalation", "model_profile": "model_profile"}


def test_every_bench_cli_default_is_the_bench_options_default():
    args = vars(build_parser().parse_args(["--model", "m", "--label", "pl-x"]))
    defaults = BenchOptions()
    drift = {cli: (args[cli], getattr(defaults, f)) for cli, f in CLI_TO_FIELD.items() if args[cli] != getattr(defaults, f)}
    assert drift == {}, f"WIRING-1: a bench.run default differs from the BenchOptions default it feeds (cli, dataclass): {drift}"
    covered = set(CLI_TO_FIELD.values()) | {"hooks", "run_overrides"}  # --hooks and --cfg build these from strings
    assert {f.name for f in fields(BenchOptions)} <= covered, "a new BenchOptions field needs its CLI default pinned here"


def _sources() -> str:
    return "\n".join(p.read_text() for r in ("locarness", "bench") for p in sorted((ROOT / r).rglob("*.py"))
                     if "__pycache__" not in p.parts and "spreadsheet" not in p.parts)


def test_every_config_field_is_read_outside_its_class():
    text = _sources()
    unread = [f"{cls.__name__}.{f.name}" for cls in (RunConfig, BenchOptions) for f in fields(cls)
              if not re.search(rf"\.{f.name}\b|\b{f.name}=(?!=)", text)]
    assert unread == [], f"WIRING-1: fields nothing reads (a flag that cannot fire): {unread}"
