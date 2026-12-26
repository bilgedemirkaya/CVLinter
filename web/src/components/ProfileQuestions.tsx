"use client";

import type { Level, Profile, TargetRole } from "@/lib/api";

const LEVELS: [Level, string][] = [
  ["junior", "Junior"],
  ["mid", "Mid"],
  ["senior", "Senior"],
  ["staff", "Staff+"],
];

const ROLES: [TargetRole, string][] = [
  ["frontend", "Frontend"],
  ["backend", "Backend"],
  ["fullstack", "Full-stack"],
  ["mobile", "Mobile"],
  ["ml", "ML"],
  ["devops", "DevOps"],
];

/* "Senior · backend", or null when nothing is answered. */
export function describeProfile(profile: Profile): string | null {
  const level = LEVELS.find(([id]) => id === profile.level)?.[1];
  const role = ROLES.find(([id]) => id === profile.role)?.[1];
  const parts = [level, role && role.toLowerCase()].filter(Boolean);
  return parts.length ? parts.join(" · ") : null;
}

/* One row of choices. Clicking the chosen one again clears it: every
   answer is optional. */
function Choices<T extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: [T, string][];
  value: T | null;
  onChange: (value: T | null) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-2 font-mono text-xs tracking-[0.02em] text-ink-faint">
        {label}
      </legend>
      <div className="flex flex-wrap gap-2">
        {options.map(([id, text]) => {
          const chosen = value === id;
          return (
            <button
              key={id}
              type="button"
              aria-pressed={chosen}
              onClick={() => onChange(chosen ? null : id)}
              className={`rounded-md border px-3 py-1.5 text-sm transition-colors duration-120 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                chosen
                  ? "border-accent bg-accent/10 text-ink"
                  : "border-line text-ink-soft hover:border-ink-faint hover:text-ink"
              }`}
            >
              {text}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}

export function ProfileQuestions({
  value,
  onChange,
}: {
  value: Profile;
  onChange: (profile: Profile) => void;
}) {
  return (
    <div className="space-y-4">
      <Choices
        label="Your level"
        options={LEVELS}
        value={value.level}
        onChange={(level) => onChange({ ...value, level })}
      />
      <Choices
        label="Applying for"
        options={ROLES}
        value={value.role}
        onChange={(role) => onChange({ ...value, role })}
      />
    </div>
  );
}
