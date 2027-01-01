# AGENTS.md

Instructions for AI coding agents, and a quick start for people.

Classifies market phases from price history and keeps track of portfolios and alerts, on your own machine. A Python back end with a Next.js interface. [CONTRIBUTING.md](CONTRIBUTING.md) applies too.

## Set up and check

You need Python 3.11 or newer, and Node 22 for the interface.

```bash
pip install -e .
pytest -q
```

API tests can request the `app` fixture for a fresh app backed by `tmp_path`.
Define `TEST_API_KEY` or `TEST_API_KEYS` in the test module for custom credentials.
Use `monkeypatch` for overrides and call `create_app()` after setting them.
Changing the environment at import time affects other test files during collection.

For changes to the interface:

```bash
cd web
npm ci
npm run build
```

The tests need no accounts, no keys and no live market data.

## Where things are

- `src/signalclaw/portfolio`, `alerts`: stored as JSON files
- `src/signalclaw/notifier`, `webhooks`: sending messages, with retries
- `src/signalclaw/execution`, `engine`: simulation and signals
- `src/signalclaw/api`, `audit`, `sessions`: the API, its limits, the audit log and sign-in
- `web/`: the interface
- `tests/`: the tests

## Rules for this project

- This is a simulation and analysis tool. It must never place real trades.
- A signal may only use data that was known at that time.
- Stored data must survive a crash and several requests at once.
- Tests must not depend on the current date, the network or randomness without a fixed seed.
- Don't present results as financial advice.

## Pull requests

- Fix one issue per pull request, and keep the change small.
- Start with a test that fails, then fix the code. The test should pass afterwards.
- Run the checks above and say in the pull request what you ran and what happened. If something fails, say so.
- Link the issue, for example `Fixes #1`, and explain in plain words what was wrong and why the change fixes it.
- Don't reformat code you didn't change, add dependencies without a reason, or weaken a test to make it pass.
- Never commit keys, tokens or personal data. Use made-up values in tests.

Good places to start: [issues labelled `agent-friendly`](https://github.com/Sanjays2402/signalclaw/issues?q=is%3Aissue+is%3Aopen+label%3Aagent-friendly). Each one says when the work counts as done.
