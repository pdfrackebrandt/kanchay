# platform/: local prototype (not live)
Implements docs/PLATFORM_SPEC.md in `core.py` (Python stdlib + SQLite). Payments and identity verification are
stubs (`StubPayment`, `StubIdentity`). No network calls, no real money, no external accounts.
Credits can only be earned (PhD grant, winning disputes against AI referees) and expire after 365 days.

    python3 -m unittest discover -s platform/tests -v
