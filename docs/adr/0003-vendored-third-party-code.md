# 0003: Vendored third-party code keeps its upstream comments

Status: accepted.

## Context
`third_party/` holds permissively licensed upstream code (MIT, Apache-2.0, BSD), copied unchanged with its LICENSE and upstream commit. The comment ratchet forbids new comments in our own code.

## Decision
Upstream files under `third_party/` are not edited, so their existing comments stay. Their counts enter `tools/comment_baseline.json` at the upstream value when the file is added; any later rise still fails the ratchet.

## Why
Editing vendored files would break the "unchanged upstream" claim that the attribution and the head-to-head comparison rely on.
