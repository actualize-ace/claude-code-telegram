# Dev profile: claude-code-telegram (ACE fork)

Plans live in: docs/plans
Plan format: not set yet
Sensitive paths: src/security/, src/claude/sdk_integration.py, src/claude/session.py, src/bot/core.py
Checks, cheapest first: `.venv-test/bin/python -m pytest -q -p no:cacheprovider --no-cov tests/unit/test_bot`, then `.venv-test/bin/python -m pytest -q -p no:cacheprovider --no-cov`, then the Windows test run on a GitHub runner (the one that proved ace-v1.2 and ace-v1.3)
Second-model reviewer: not set yet
Branching: not set yet
Release: not set yet
