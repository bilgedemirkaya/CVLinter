# Cvlinter

A CV checker for software engineers. Like ESLint, but for your CV.

**Try it: [cvlinter.com](https://cvlinter.com).** Free, no account, and we don't store your CV. Or open the [sample report](https://cvlinter.com/sample), which comes with a job already matched.

## What it does

1. **Read.** Upload your CV and see what hiring software pulls from it, and where it gets it wrong: joined bullets, a lost section, a misread date. The plain text tab shows what an AI screener would be given.
2. **See what you could earn.** A pay range to aim for in your next job, for your level and city, from public salary surveys. Worked out in your browser.
3. **Fix.** Problems are marked on the CV itself, the way a linter marks code. Typos and small things have a one-click fix. Everything else you edit in place.
4. **Match a role.** Paste a job post and get everything it asks for, sorted: you have it, close match, only listed, not in your CV. Each row quotes the line from your CV that shows it. Each gap gets a next step: something to go and do, never something to write.
5. **Prepare for the interview.** The questions an interviewer for that job would likely ask you: digging into the lines the job cares about, and "what would you do" scenarios for the gaps.
6. **Download** a clean PDF that hiring software reads correctly.

## Why it's different

- **It never writes your CV.** The AI sorts and points. Every word on the CV is yours, and tailoring for a job only moves, cuts or opens your own lines.
- **It shows its work.** Every check and every score is explained on the [guide](https://cvlinter.com/guide). No black-box "ATS score", and no AI score for your writing.
- **It checks the AI.** Every row of a job match is checked in code against your CV. Anything it can't back with a real line is dropped.
- **It's built for software engineers only.** The checks, the pay data, the next steps and the interview questions are about software roles. When a job is a different field (web engineering to AI safety research, say), it says so and points you at ways to build a track record.
- **It's honest about what software reads.** See [what four readers pull from three made-up CVs](docs/extraction-table.md).

## How it works

```
web/   Next.js 15, TypeScript, Tailwind (deployed on Vercel)
api/   Python 3.12, FastAPI, Pydantic (deployed on Fly.io)
```

- **Reading the CV:** [Affinda](https://affinda.com)'s resume parser, with our own reader (pdfplumber or python-docx text plus one Claude Haiku call) as the automatic backup.
- **Checks:** every check is listed in `api/app/rules.py`, and /guide shows the same list. Most are plain Python; three use one batched Haiku call that judges every bullet.
- **Job match:** one Haiku call classifies the job's asks; code then checks every claim against the CV and drops anything it can't back.
- **Interview prep:** one more Haiku call, only when you ask, writes questions from the lines the match already backed. Code drops any question that points at a line the match didn't cite.
- **Pay:** Stack Overflow Developer Survey data, with US states and 35 countries, bundled into the web app. Your current pay never leaves the browser.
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
./check.sh
```

It runs everything CI runs: tests, lint, types and formatting for the API and the web app. Tests run offline: every external API is stubbed, and the test CVs are made up.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Project context and design rules are in [CLAUDE.md](CLAUDE.md), the plan in [ROADMAP.md](ROADMAP.md).

## Privacy

CVs are personal data. The live site keeps them in memory only, never on disk, and logs only counts of which checks fired. See [cvlinter.com/privacy](https://cvlinter.com/privacy).

## Support

Cvlinter is free. The AI calls cost a little each, so if it helped, you can [buy me a coffee](https://buymeacoffee.com/bilgedemirkaya).

## License

[MIT](LICENSE)
