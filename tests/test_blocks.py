from locarness.blocks import split_markdown


def kinds(text):
    return [k for k, _ in split_markdown(text)]


def test_paragraphs_lists_tables_code_headings():
    text = """# Title

First paragraph
continues here.

- item one
- item two
  continued

| a | b |
|---|---|
| 1 | 2 |

```python
x = 1

y = 2
```

Last paragraph."""
    blocks = split_markdown(text)
    assert [k for k, _ in blocks] == ["heading", "para", "list", "table", "code", "para"]
    assert blocks[1][1] == "First paragraph\ncontinues here."
    assert blocks[2][1].endswith("continued")
    assert "y = 2" in blocks[4][1]  # blank line inside code does not split it


def test_loose_list_stays_one_block():
    assert kinds("1. one\n\n2. two\n\n3. three") == ["list"]


def test_paragraph_directly_after_list_is_separate():
    assert kinds("- a\n- b\n\nAfter the list.") == ["list", "para"]


def test_empty_input():
    assert split_markdown("") == []
    assert split_markdown("\n\n  \n") == []


def test_unclosed_fence_keeps_the_rest_as_code():
    assert kinds("text\n\n```\ncode without end") == ["para", "code"]


def test_one_liner_keeps_identifiers_the_first_sentence_drops():
    from locarness.blocks import identifiers, one_liner

    text = (
        "exit 1\n======\nFAIL: test_invalid_refs (tests.test_e06_refs_hidden.TestE06RefsHidden)\n"
        "AssertionError: SheetSyntaxError not raised by parse_ref('A0') in sheet/refs.py, see D-012 and expr.4"
    )
    line = one_liner(text)
    assert line.startswith("exit 1")
    for ident in ("test_invalid_refs", "SheetSyntaxError", "parse_ref", "sheet/refs.py", "D-012", "expr.4"):
        assert ident in line, ident
    assert len(line) <= 200
    assert one_liner("Plain words only.") == "Plain words only."
    assert "sheet/refs.py" in identifiers(text)
