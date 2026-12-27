# Cvlinter

A CV checker for software engineers. Like ESLint, but for your CV.

**Try it: [cvlinter.com](https://cvlinter.com).** Free, no account, nothing stored.

1. **Upload your CV.** See what hiring software reads from it, and where it gets it wrong.
2. **Fix it.** Problems are marked on the CV itself, the way a linter marks code. Typos and small things have a one-click fix. Everything else you edit in place.
3. **See what you could earn.** A pay range for your level and city, from public survey data.
4. **Match a role.** Paste a job post and get a table of what it asks for: what you have, what's close, what's missing, with the line from your CV that shows it.
5. **Download** a clean PDF that hiring software reads correctly.

It never rewrites your CV with AI. The AI only classifies and points; every word on the CV is yours. Every check and every score is explained on the [guide](https://cvlinter.com/guide).

## How it works

```
web/   Next.js 15, TypeScript, Tailwind (deployed on Vercel)
api/   Python 3.12, FastAPI, Pydantic (deployed on Fly.io)
```

- **Reading the CV:** [Affinda](https://affinda.com)'s resume parser, with our own reader (pdfplumber or python-docx text plus one Claude Haiku call) as the automatic backup.
- **Checks:** 32 checks, all listed in `api/app/rules.py`. Most are plain Python; three use one batched Haiku call that judges every bullet.
- **Job match:** one Haiku call classifies the job's asks; code then checks every claim against the CV and drops anything it can't back.
- **PDF:** the preview and the download come from the same HTML template, rendered with WeasyPrint.

## Run it yourself

You need [uv](https://docs.astral.sh/uv/), [pnpm](https://pnpm.io), and an [Anthropic API key](https://console.anthropic.com) (for job match, the bullet checks and our own reader). An Affinda key is optional: without one, set `PARSER=own` and our own reader does the work.

```sh
cp api/.env.example .env    # then fill in the keys you have
cd api && uv sync && cd ..
cd web && pnpm install && cd ..
./dev.sh                    # api on :8001, web on :3000
```

On macOS, the PDF export needs Pango: `brew install pango`.

## Tests

```sh
cd api && uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy
cd web && pnpm exec tsc --noEmit && pnpm exec eslint .
```

Tests run offline: every external API is stubbed. Test files made from real CVs never enter the repo, and tests that need one skip when it's missing.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Project context and design rules are in [CLAUDE.md](CLAUDE.md), the plan in [ROADMAP.md](ROADMAP.md).

## Privacy

CVs are personal data. The live site keeps them in memory only, never on disk, and logs only counts of which checks fired. See [cvlinter.com/privacy](https://cvlinter.com/privacy).

## License

[MIT](LICENSE)
