"""D-206: whether a slice hands its files on is the check `done` runs: gates, the acceptance, the hooks' proofs."""
from locarness.handoff import acceptance_green
from locarness.proofs import PROOF_CMD
from locarness.run_types import RunConfig
from locarness.sandbox import CmdResult

PROOF = '''import unittest


class P(unittest.TestCase):
    def test_g1_one(self):
        """The first goal"""
'''


class Sandbox:
    """A sandbox that answers by command: what the acceptance, the gate and the proofs return."""

    def __init__(self, accept=0, gate=0, proof="ok"):
        self.exits = {"accept": accept, "lint": gate}
        self.proof = proof
        self.cmds = []

    def __call__(self, cmd, workdir, **kw):
        self.cmds.append(cmd)
        if cmd == PROOF_CMD:
            return CmdResult(0, f"test_g1_one (tests_proof.test_x.P.test_g1_one)\nThe first goal ... {self.proof}\n", 0.0, False)
        return CmdResult(self.exits.get(cmd, 0), "", 0.0, False)


def verdict(monkeypatch, tmp_path, sandbox, hooks=(), gates=()):
    monkeypatch.setattr("locarness.handoff.run_in_sandbox", sandbox)
    (tmp_path / "tests_proof").mkdir(exist_ok=True)
    (tmp_path / "tests_proof" / "test_x.py").write_text(PROOF)
    return acceptance_green(tmp_path, "accept", RunConfig(gates=list(gates)), list(hooks))


def test_the_acceptance_decides_and_the_hooks_proofs_must_hold_too(monkeypatch, tmp_path):
    assert verdict(monkeypatch, tmp_path, Sandbox()) is True, "a green acceptance with no hooks hands on"
    assert verdict(monkeypatch, tmp_path, Sandbox(accept=1)) is False, "HANDOFF-accept: a red acceptance does not hand on"
    assert verdict(monkeypatch, tmp_path, Sandbox(), hooks=["prove"]) is True, "a green acceptance and a proven goal hand on"
    assert verdict(monkeypatch, tmp_path, Sandbox(proof="FAIL"), hooks=["prove"]) is False, "HANDOFF-proofs: an unproven goal does not hand on, as `done` is vetoed"


def test_a_failing_gate_stops_the_check_before_the_acceptance(monkeypatch, tmp_path):
    sandbox = Sandbox(gate=1)
    assert verdict(monkeypatch, tmp_path, sandbox, gates=["lint"]) is False and sandbox.cmds == ["lint"], (
        "HANDOFF-gates: a gate that fails stops the check there, as GATE-1 does on `done`")
