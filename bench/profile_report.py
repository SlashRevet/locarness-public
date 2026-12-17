"""D-112's offline criterion: the rule's verdict for every bench item against the table (the record's verdict).

    uv run python -m bench.profile_report
Prints one line per item (the rule's profile and why, the table's, agree?) and the agreement count; no model, no GPU."""
from __future__ import annotations

from bench.kit import Project
from bench.profiles import shape_for
from locarness.profile import profile_by_rule


def main() -> None:
    project = Project()
    agree = 0
    for item in project.items:
        shape = shape_for(project, item)
        rule, why = profile_by_rule(shape)
        table = item.profile or "arm"
        ok = rule.name == table
        agree += ok
        print(f"{item.id} table={table:5} rule={rule.name:5} {'agree' if ok else 'DIFFER'} | names={len(shape.names)} existing={len(shape.existing)} "
              f"callers={sum(shape.callers_elsewhere.values())} contract={list(shape.contract_named)} largest={shape.largest} in_largest={list(shape.in_largest)} | {why}")
    print(f"agreement: {agree} of {len(project.items)}")


if __name__ == "__main__":
    main()
