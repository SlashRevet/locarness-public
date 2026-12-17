"""ONBOARD-1 (D-107): the initial run on an existing project, read-only and code-built.

Like graphify's first build, it starts no work and makes no model call: it reads the project and records what it
found, each finding with its source, for the owner to name and confirm. Seven units with one job each, in the order
`run.initial_run` calls them: `shape` and `profile` (1), `graph` (2), `domains` (3), `vocab` (4), `sources` (5, the decision
inventory), `report` (6, the first anchors) and `review` (7, the review list). The 27B model never sees any of it
directly (D-085); it meets the project later through the mini-map and the vocabulary.
"""
