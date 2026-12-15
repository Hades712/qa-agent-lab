# QA Agent Lab

A personal learning lab for AI-assisted test design with CI quality gates.

It shows a simple, honest workflow: a user story goes in, reviewable test cases come out,
and every change to the code passes automated tests, coverage and security checks before it is merged.

[![CI](https://github.com/Hades712/qa-agent-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/Hades712/qa-agent-lab/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Hades712/qa-agent-lab/actions/workflows/codeql.yml/badge.svg)](https://github.com/Hades712/qa-agent-lab/actions/workflows/codeql.yml)

## What is inside

| Part | What it does |
| --- | --- |
| `app/cart.py` | A small shopping cart (discount codes, shipping, rounding) used as the system under test |
| `requirements/cart_discounts.md` | The user story with 10 acceptance criteria |
| `tests/` | 30 pytest tests, including boundary and negative cases |
| `agent/testgen.py` | Test case generator: turns a user story into positive, negative and boundary test cases |
| `.github/workflows/` | CI pipeline with lint, tests, coverage gate and CodeQL security scan |

## How the pipeline works

```
push / pull request
   -> lint (ruff)
   -> tests (pytest)
   -> coverage gate (fails below 85%)
   -> test case generation from the sample story (uploaded as an artifact)
   -> CodeQL security scan
```

A change that breaks a test, drops coverage or introduces a security finding does not pass.

## Test case generator

Offline mode is deterministic and needs no API key. It creates:

- one **positive** case per acceptance criterion,
- a **negative** case where the wording forbids something ("must not", "cannot", "rejected"),
- **boundary** cases where the criterion names a limit ("at least 1", "cannot exceed 99", "200.00 or more").

AI mode (`--ai`) adds cases suggested by an LLM on top of the offline baseline.
The response is validated, and if anything fails the tool falls back to the offline result.
All generated cases are drafts for a human tester to review.

```bash
# Offline, markdown table
python -m agent.testgen requirements/cart_discounts.md

# CSV, ready to import into a test management tool
python -m agent.testgen requirements/cart_discounts.md --format csv --out cases.csv

# With AI suggestions (needs ANTHROPIC_API_KEY in your environment)
pip install -e ".[ai]"
python -m agent.testgen requirements/cart_discounts.md --ai
```

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest --cov
ruff check .
```

## Security

- API keys live only in a local `.env` file (ignored by git) or in GitHub Actions secrets.
- Dependabot keeps dependencies and actions up to date.
- CodeQL scans the code on every push and weekly.

## About

Built independently as a learning and portfolio project, using public example data only.
