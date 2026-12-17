"""Self-check of a benchmark kit: every hidden test passes on its reference stage and fails before;
every PROVE-1 proof (bench/proofs.py) fails on its start state and passes on the reference; every item's
regression proofs (earlier proofs minus declared supersessions, D-082) are green on its start state.

    uv run python -m bench.check [project]
"""
import sys
import tempfile
from pathlib import Path

from bench.kit import Project
from bench.proofs import check_proofs, check_regression_proofs, check_supersessions


def main() -> int:
    project = Project(sys.argv[1] if len(sys.argv) > 1 else "spreadsheet")
    with tempfile.TemporaryDirectory(prefix="bench-check-") as tmp:
        problems = project.check_reference(Path(tmp))
        proofs, proof_problems = check_proofs(project, Path(tmp))
        problems += proof_problems + check_supersessions(project) + check_regression_proofs(project, Path(tmp))
    for p in problems:
        print("PROBLEM:", p, "\n")
    print(f"{len(project.items)} items, {proofs} proof files and every start state's regression proofs checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
