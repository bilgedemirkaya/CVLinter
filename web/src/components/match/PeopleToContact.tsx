import type { JobFacts } from "@/lib/api";
import { eyebrow } from "@/components/ui/styles";

const link = "text-accent hover:text-accent-hover";

function linkedInSearch(words: string): string {
  return `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(words)}`;
}

/* People the post names, and its contact emails. A short note to the
   hiring manager can get an application read; we link to a LinkedIn
   search rather than guess at a profile. */
export function PeopleToContact({ job }: { job: JobFacts }) {
  if (job.contacts.length === 0 && job.emails.length === 0 && !job.company) {
    return null;
  }
  return (
    <div className="mt-6">
      <p className={eyebrow}>Reach out</p>
      <ul className="mt-2 space-y-1.5 text-sm text-ink-soft">
        {job.contacts.map((person) => (
          <li key={person.name}>
            <span className="text-ink">{person.name}</span>
            {person.role && `, ${person.role}`}:{" "}
            <a
              href={linkedInSearch(
                [person.name, job.company].filter(Boolean).join(" "),
              )}
              target="_blank"
              rel="noopener noreferrer"
              className={link}
            >
              find on LinkedIn
            </a>
          </li>
        ))}
        {job.emails.map((email) => (
          <li key={email}>
            Email:{" "}
            <a href={`mailto:${email}`} className={link}>
              {email}
            </a>
          </li>
        ))}
        {job.contacts.length === 0 && job.company && (
          <li>
            <a
              href={linkedInSearch(`${job.company} recruiter`)}
              target="_blank"
              rel="noopener noreferrer"
              className={link}
            >
              Find recruiters at {job.company} on LinkedIn
            </a>
          </li>
        )}
      </ul>
    </div>
  );
}
