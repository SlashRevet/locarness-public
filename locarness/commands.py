"""A shell command as it runs (R-036, R-047): one reading shared by the moment-rule surfacer and the rule routers.

Moved out of `tools/rule_surfacer.py` (R-162) so library code can read commands the way the live hook does.
"""
from __future__ import annotations

import re

# a heredoc: the operator line keeps what follows the marker, the body up to the end marker (or the end) goes
_HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?(?:^[ \t]*\2[ \t]*$|\Z)", re.S | re.M)
_QUOTED = re.compile(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"")


def executed(command: str) -> str:
    """The command as it runs, without the text it carries (R-036): heredoc bodies and quoted strings holding whitespace
    (prose, code, a commit message) are dropped; a quoted single token (a path like "runs/p0/x/summary.json") stays,
    so a quoted run path still fires (R-047). Known blind spot: `bash -c "…bench.run…"` no longer fires."""
    no_bodies = _HEREDOC.sub(lambda m: "<<" + m.group(3), command)
    return _QUOTED.sub(lambda m: "''" if re.search(r"\s", m.group(0)) else m.group(0), no_bodies)
