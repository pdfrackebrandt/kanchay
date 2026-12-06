# 0002: The AI opinion line is shown in a neutral colour

Status: accepted (UI honesty rule, see docs/OWNER_DECISIONS.md).

## Context
`web/ui.py` shows the average "likely to hold" probability from free AI referee models.

## Decision
The line uses the neutral style, never a success or danger colour.

## Why
On the 39-claim benchmark these models are no better than a coin flip, so colouring the number green or red would signal a confidence it has not earned.
