import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Privacy",
  description:
    "Where your CV goes when Cvlinter checks it: every service, what it receives, and how long it keeps it. We don't store your CV.",
};

/* The privacy register: every service that touches CV data, what it
   receives, and what persists. This page changes in the same release as
   the behavior it describes, same rule as the guide. */

function Eyebrow({ id, children }: { id?: string; children: React.ReactNode }) {
  return (
    <h2
      id={id}
      className="mb-3 mt-12 scroll-mt-6 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint"
    >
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
          Short version: we don&apos;t store your CV. It&apos;s processed in
          memory, with no accounts, no database, no cookies. Below is every
          service that touches it, what each one receives, and what persists.
          When this behavior changes, this page changes in the same release.
        </p>
      </header>

      <Eyebrow id="register">The register</Eyebrow>
      <div className="space-y-4">
        <Service name="Cvlinter server (Fly.io)" role="runs the checks">
          <p>
            Your browser sends the CV file straight to our server in Amsterdam.
            Reading, scoring, the checks, job match, and the PDF download all
            happen in memory there. No database, nothing written to disk.
            Results stay in memory for a short while, so sending the same CV
            again doesn&apos;t redo the work, then they&apos;re deleted.
          </p>
        </Service>

        <Service name="Affinda" role="reads the file">
          <p>
            Commercial CV-reading software, the same kind real hiring systems
            use. We send your CV file to Affinda&apos;s EU servers and ask them
            to delete it as soon as they&apos;ve read it. We keep what they read
            in memory only. If Affinda is down or busy, or today&apos;s limit of
            Affinda reads is used up, our own reader takes over: the text of
            your CV goes to Anthropic (below) to be sorted into fields.
          </p>
        </Service>

        <Service name="Anthropic" role="AI checks">
          <p>
            Four things send text to Anthropic&apos;s Claude AI. Our backup
            reader, only when Affinda can&apos;t answer or today&apos;s limit is
            used up, sends your CV&apos;s text to be sorted into fields. The
            writing checks send your bullets and summary, and the AI only labels
            them (for example &quot;describes a duty, not a result&quot;). Job
            match sends the job post you paste along with your CV&apos;s lines,
            and the AI only sorts the post&apos;s asks and points at your lines.
            Interview prep, only when you ask for it, sends the same post and
            lines, and the AI writes questions an interviewer might ask. None of
            them can send back rewritten CV text. Anthropic does not train its
            models on this data, and deletes it within 30 days.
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
          <p>
            Also counts visits with Vercel Web Analytics: which page, the site
            you came from, your country, device and browser. No cookies, and
            nothing that identifies you. It never sees your CV or anything you
            type.
          </p>
        </Service>
      </div>

      <Eyebrow>What we record</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        One log line per CV: which checks went off and how often, section
        scores, file type, how long it took. Never the CV&apos;s content, your
        name, employers, skills, or the filename. An automated test enforces
        this: a log line containing CV content fails the build. Like any web
        service, our hosts also keep short-lived server logs (IP addresses,
        times). To stop abuse we count requests per IP address in memory, and
        write nothing down.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        If you mark a problem as wrong, one more log line: the name of the check
        and which reader read your CV. Nothing from the line it was on. It tells
        us which checks misfire.
      </p>

      <Eyebrow>What lives in your browser</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Your theme choice (light or dark), saved in your browser. That&apos;s
        the complete list. Your report exists only on your screen: reload the
        page and it&apos;s gone, along with any fixes you approved. The pay
        range is worked out in your browser too, so pay you type into it is
        never sent anywhere.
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
