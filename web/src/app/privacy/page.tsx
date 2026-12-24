import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Privacy",
  description:
    "Where your CV goes when Cvlinter checks it: every service, what it receives, and what persists. Nothing is stored.",
};

/* The privacy register: every service that touches CV data, what it
   receives, and what persists. This page changes in the same release as
   the behavior it describes, same rule as the guide. */

function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="mb-3 mt-12 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
      {children}
    </h2>
  );
}

function Service({
  name,
  role,
  children,
}: {
  name: string;
  role: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-line bg-surface p-5">
      <p className="font-mono text-sm text-ink">
        {name} <span className="text-ink-faint">· {role}</span>
      </p>
      <div className="mt-2 space-y-2 text-sm leading-relaxed text-ink-soft">
        {children}
      </div>
    </div>
  );
}

export default function PrivacyPage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-6 py-16">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">
          Where your CV goes
        </h1>
        <p className="mt-3 leading-relaxed text-ink-soft">
          Short version: your CV is processed in memory and never stored. No
          accounts, no database, no cookies, no analytics scripts. Below is
          every service that touches it, what each one receives, and what
          persists. When this behavior changes, this page changes in the same
          release.
        </p>
      </header>

      <Eyebrow>The register</Eyebrow>
      <div className="space-y-4">
        <Service name="Cvlinter API (Fly.io)" role="runs the checks">
          <p>
            Your browser uploads the CV file straight to our API in Amsterdam.
            Parsing, scoring, lint, matching, and the PDF export all happen in
            memory there. No database, nothing written to disk. Results are held
            briefly in server memory so repeat requests for the same CV
            don&apos;t re-run, then evicted.
          </p>
        </Service>

        <Service name="Affinda" role="parses the file">
          <p>
            The same commercial parsing engine real ATSs use. We send your CV
            file to Affinda&apos;s EU servers and ask them to delete the
            document as soon as the parse returns. We keep the extracted fields
            in memory only.
          </p>
        </Service>

        <Service name="Anthropic" role="classifies wording">
          <p>
            Three features send text to the Claude API: content lint sends your
            bullets and summary for classification, the fix flow sends one
            flagged sentence with the answers you typed, and job match sends the
            job post you paste with your CV&apos;s lines. Anthropic does not
            train models on API data. The output schemas carry classifications,
            line numbers, or one revised sentence, nothing else.
          </p>
        </Service>

        <Service name="Resend" role="delivers contact messages">
          <p>
            Only if you use the contact form. Your name, your email, and your
            message pass through Resend to reach our inbox, and nothing about
            them is stored on our side. Mailing us directly skips this service
            entirely.
          </p>
        </Service>

        <Service name="Vercel" role="serves this site">
          <p>
            Hosts the pages you&apos;re reading. Your CV never passes through
            it: the upload goes from your browser directly to the API.
          </p>
        </Service>
      </div>

      <Eyebrow>What we record</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        One log line per parse: which checks fired and how often, section
        scores, file type, duration. Never the CV&apos;s content, your name,
        employers, skills, or the filename. A test pins this: CV content in a
        telemetry line fails the build. Like any web service, our hosts also
        keep short-lived infrastructure logs (IP addresses, timestamps). Our
        rate limiting counts requests per IP in memory and writes nothing.
      </p>

      <Eyebrow>What lives in your browser</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Your theme choice, in localStorage. That&apos;s the complete list. Your
        report exists only on your screen: reload the page and it&apos;s gone,
        along with any fixes you approved.
      </p>

      <Eyebrow>What we never do</Eyebrow>
      <ul className="space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>Store your CV, on disk or in a database.</li>
        <li>Use your CV to train anything.</li>
        <li>Share it with anyone beyond the services listed above.</li>
        <li>Set cookies or load third-party trackers.</li>
      </ul>
    </main>
  );
}
