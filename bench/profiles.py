"""D-112: the bench applies a profile per item on one load (`--profiles`): the item's table entry or the rule on its shape
decides thinking and effort for that item's model client; the choice and the shape go into the run's summary entry."""
from __future__ import annotations

import tempfile
from dataclasses import asdict
from pathlib import Path

from bench.kit import Item, Project
from locarness.llm import OpenAICompatModel
from locarness.profile import Shape, profile_for, shape_of

WRITE_ROOTS = ["sheet"]  # the bench's write roots (run_config): where an item's shape is read


def shape_for(project: Project, item: Item) -> Shape:
    """The item's shape on a throwaway copy of its start state."""
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "ws"
        project.make_workspace(item, ws)
        return shape_of(item.request, ws, WRITE_ROOTS)


def model_for(project: Project, item: Item, model: str, base_url: str, label: str) -> tuple[OpenAICompatModel, dict]:
    """The item's model client and the record of the choice: {"profile", "source", "why", "shape"}."""
    shape = None if item.profile else shape_for(project, item)
    profile, source, why = profile_for(item.profile, shape)
    client = OpenAICompatModel(model, base_url, thinking=profile.thinking, effort=profile.effort, label=label)
    record = {"profile": profile.name, "source": source, "why": why, **({"shape": asdict(shape)} if shape else {})}
    return client, record


__all__ = ["model_for", "shape_for", "WRITE_ROOTS"]
