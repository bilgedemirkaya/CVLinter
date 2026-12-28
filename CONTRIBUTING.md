# Contributing

Thanks for helping. Issues and pull requests are welcome. For anything
bigger than a small fix, open an issue first so we can agree on the approach.

## What the project won't bend on

1. **No AI rewriting of anyone's CV.** The AI checks classify; they never
   write. Suggestions use only the user's own words.
2. **Transparent scores.** Every number is broken down and explained on
   /guide, and /guide changes in the same pull request as the scoring code.
   There is no content-quality score, ever: problems are listed, not graded.
3. **Software engineers only.** No checks for other fields.
4. **No gamification.** No badges, streaks, points or confetti.
5. **Plain English.** In everything a user sees: short sentences, no
   jargon, no em dashes.

[CLAUDE.md](CLAUDE.md) has the longer version, plus the code standards.

## Set up

```sh
cp api/.env.example .env    # fill in the keys you have, or none (see below)
cd api && uv sync && cd ..
cd web && pnpm install && cd ..
./dev.sh                    # api on :8001, web on :3000
```

On macOS, the PDF export needs Pango: `brew install pango`.

## Work on a check without any keys

You don't need an Affinda or Anthropic key to work on a check:

- **See it in the app:** open http://localhost:3000/sample. The sample report
  is built from a made-up CV (`api/tests/data/sample_affinda.json`) and needs
  no API key.
- **Test it:** checks live in `api/app/checks/`. The tests build small
  made-up CVs in code (see `_doc()` in `api/tests/test_content_lint.py`) and
  call the check directly. Add a test that names the case you are fixing.

Keys are only needed to read new CV files (Affinda, or `PARSER=own` with an
Anthropic key) and for job match and the AI writing checks.

## Making a change

1. Run `./check.sh` before you open a pull request. It is exactly what CI
   runs: tests, lint, types and formatting for both halves.
2. Adding or changing a check? Describe it in `api/app/rules.py`, then run
   `uv run python scripts/build_rule_catalog.py` and
   `uv run python scripts/build_sample_report.py` from `api/`, and commit
   the files they write. `./check.sh` fails if you forget.
3. A fix for a check that fired wrongly comes with a test that names the case.
4. Each script in `api/scripts/` says at the top what it needs to run.

## Never commit

- Real CVs, or anything parsed from one. Use made-up people
  (`jane@example.com`, `+44 7700 900123`).
- Keys or tokens. They belong in your local `.env`, which git ignores.
