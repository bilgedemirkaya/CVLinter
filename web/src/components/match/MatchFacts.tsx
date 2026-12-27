import type { JobFacts, JobMatch, PostedPay, TitleCheck } from "@/lib/api";
import { countryInSentence, formatPay, rolePay } from "@/lib/pay";

/* The short lines under the readiness score: how much of the post the CV
   covers, where the job is, whether the latest title fits, and the pay. */

const link = "text-xs text-accent hover:text-accent-hover";

export function MatchFacts({ match }: { match: JobMatch }) {
  return (
    <div className="mt-5 space-y-1">
      <Coverage match={match} />
      <WorkMode job={match.job} />
      <LatestTitle check={match.title_check} />
      <PostedPayLine pay={match.posted_pay} job={match.job} />
    </div>
  );
}

function Coverage({ match }: { match: JobMatch }) {
  const close = match.close > 0 ? `, plus ${match.close} close` : "";
  return (
    <p className="text-sm text-ink">
      You have {match.have} of {match.asks.length} things it asks for{close}.{" "}
      <a href="/guide#job-match" className={link}>
        how
      </a>
    </p>
  );
}

// Where and how the job is done, from the post's own words.
function WorkMode({ job }: { job: JobFacts }) {
  const parts = [job.work_mode, job.city].filter(Boolean);
  if (parts.length === 0) return null;
  return <p className="text-sm text-ink">{parts.join(" · ")}</p>;
}

// Recruiter tools often search the latest title only.
function LatestTitle({ check }: { check: TitleCheck | null }) {
  if (!check) return null;
  return (
    <p className="text-sm text-warn">
      Your latest title, &quot;{check.cv_title}&quot;, is {check.reason} than
      &quot;{check.job_title}&quot;. Recruiter tools often filter on the latest
      title.
    </p>
  );
}

const PERIOD: Record<PostedPay["period"], string> = {
  year: "a year",
  month: "a month",
  day: "a day",
  hour: "an hour",
};

function money(amount: number, currency: string): string {
  try {
    return formatPay(amount, currency);
  } catch {
    // a currency code Intl doesn't know: show the number plainly
    return `${amount.toLocaleString("en")} ${currency}`;
  }
}

// The post's own pay, or the survey's typical range when it lists none.
function PostedPayLine({ pay, job }: { pay: PostedPay | null; job: JobFacts }) {
  if (pay) {
    const range =
      pay.low === pay.high
        ? money(pay.low, pay.currency)
        : `${money(pay.low, pay.currency)} to ${money(pay.high, pay.currency)}`;
    return (
      <p className="text-sm text-ink-soft">
        Pay: <span className="text-ink">{range}</span> {PERIOD[pay.period]}
      </p>
    );
  }
  const typical =
    job.country_code && job.years !== null
      ? rolePay(job.country_code, job.years, job.city)
      : null;
  if (!typical) return <p className="text-sm text-ink-soft">No pay listed.</p>;
  const [low, high] = typical.range;
  return (
    <p className="text-sm text-ink-soft">
      No pay listed. Typical in{" "}
      {job.city ?? countryInSentence(job.country_code!)}:{" "}
      <span className="text-ink">
        {money(low, typical.currency)} to {money(high, typical.currency)}
      </span>{" "}
      a year{" "}
      <a href="/guide#pay" className={link}>
        (estimate)
      </a>
    </p>
  );
}
