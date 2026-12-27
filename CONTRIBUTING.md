# Contributing

Thanks for helping. Issues and pull requests are welcome.

## Before you start

- Read [CLAUDE.md](CLAUDE.md). It has the principles the project won't bend on, most of all: **no AI rewriting of anyone's CV**, plain English in everything a user sees, and no em dashes in user-facing text.
- For anything bigger than a small fix, open an issue first so we can agree on the approach.

## Making a change

1. Run the stack locally (see the [README](README.md)).
2. Keep the quality gate green:
   ```sh
   cd api && uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy
   cd web && pnpm exec tsc --noEmit && pnpm exec eslint .
   ```
3. Adding or changing a check? Describe it in `api/app/rules.py`, then run
   `uv run python scripts/build_rule_catalog.py` and
   `uv run python scripts/build_sample_report.py` so the public guide stays in step.
4. A fix for a check that fired wrongly should come with a test that names the case.

## Never commit

- Real CVs, or anything parsed from one. Use made-up people (`jane@example.com`, `+44 7700 900123`).
- Keys or tokens. They belong in your local `.env`, which git ignores.
