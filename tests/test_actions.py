from locarness.actions import Action, action_schema, validate

ACTIONS = [
    Action("read_file", "read", {"path": "string"}),
    Action("run_tests", "run", {}),
]


def test_schema_has_one_branch_per_action():
    schema = action_schema(ACTIONS)
    branches = schema["properties"]["call"]["anyOf"]
    assert [b["properties"]["action"]["enum"] for b in branches] == [["read_file"], ["run_tests"]]
    assert schema["required"] == ["note", "call"]


def test_validate_accepts_a_valid_step():
    data = {"note": "look", "call": {"action": "read_file", "args": {"path": "a.py"}}}
    assert validate(data, ACTIONS) == ("read_file", {"path": "a.py"}, "look")


def test_validate_rejects_actions_outside_the_mode():
    data = {"note": "", "call": {"action": "write_file", "args": {}}}
    assert "unknown action" in validate(data, ACTIONS)


def test_validate_rejects_wrong_types_and_missing_args():
    assert "missing args" in validate({"call": {"action": "read_file", "args": {}}}, ACTIONS)
    assert "must be string" in validate({"call": {"action": "read_file", "args": {"path": 3}}}, ACTIONS)
    assert "not a JSON object" in validate([], ACTIONS)
