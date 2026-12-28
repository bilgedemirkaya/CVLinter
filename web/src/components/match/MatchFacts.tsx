import Link from "next/link";
import type { JobFacts, JobMatch, PostedPay, TitleCheck } from "@/lib/api";
import { countryInSentence, formatPay, rolePay, stateName } from "@/lib/pay";
import { inlineAction } from "@/components/ui/styles";

/* The short lines under the summary: where the job is, whether the latest
   title fits, and the pay. */

export function MatchFacts({ match }: { match: JobMatch }) {
  return (
    <div className="mt-4 space-y-1">
      <WorkMode job={match.job} />
      <LatestTitle check={match.title_check} />
      <PostedPayLine pay={match.posted_pay} job={match.job} />
    </div>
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
      ? rolePay(job.country_code, job.years, job.city, job.us_state)
      : null;
  if (!typical) return <p className="text-sm text-ink-soft">No pay listed.</p>;
  const [low, high] = typical.range;
  return (
    <p className="text-sm text-ink-soft">
      No pay listed. Typical in{" "}
      {job.city ??
        (job.us_state
          ? stateName(job.country_code!, job.us_state)
          : countryInSentence(job.country_code!))}
      :{" "}
      <span className="text-ink">
        {money(low, typical.currency)} to {money(high, typical.currency)}
      </span>{" "}
      a year{" "}
      <Link href="/guide#pay" className={`text-xs ${inlineAction}`}>
        (estimate)
      </Link>
    </p>
  );
}
