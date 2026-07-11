"use client";

import { useMemo, useState } from "react";
import type { ParseResponse, ParseSignal } from "@/lib/api";

/* The side-by-side parser preview: original CV text on the left, structured
   extraction on the right, likely mis-parses highlighted in red. Red is
   reserved for exactly this — everything else stays restrained. */

interface ParserPreviewProps {
  result: ParseResponse;
}

type SignalMap = Map<string, ParseSignal[]>;

let revealCounter = 0;
function revealStyle(index: number) {
  return { animationDelay: `${Math.min(index * 0.08, 1.5)}s` };
}

function SignalNote({ signal }: { signal: ParseSignal }) {
  const tone =
    signal.severity === "info" ? "text-neutral-500" : "text-red-400/90";
  return (
    <div className={`mt-1 text-xs leading-relaxed ${tone}`}>
      <p>{signal.message}</p>
      <p className="mt-0.5 opacity-75">{signal.why_it_matters}</p>
    </div>
  );
}

function Field({
  label,
  value,
  signals,
  index,
}: {
  label: string;
  value: string | null;
  signals?: ParseSignal[];
  index: number;
}) {
  const flagged = signals?.some((s) => s.severity !== "info");
  return (
    <div className="reveal" style={revealStyle(index)}>
      <div className="flex gap-2 font-mono text-sm">
        <span className="shrink-0 text-neutral-500">{label}:</span>
        <span
          className={
            flagged
              ? "rounded-sm bg-red-950/50 px-1 text-red-300"
              : value
                ? "text-neutral-200"
                : "text-neutral-600"
          }
        >
          {value ?? "—"}
        </span>
      </div>
      {signals?.map((s, i) => <SignalNote key={i} signal={s} />)}
    </div>
  );
}

function Card({
  title,
  children,
  index,
}: {
  title: string;
  children: React.ReactNode;
  index: number;
}) {
  return (
    <section
      className="reveal rounded-md border border-neutral-800 p-4"
      style={revealStyle(index)}
    >
      <h3 className="mb-3 font-mono text-xs uppercase tracking-widest text-neutral-500">
        {title}
      </h3>
      <div className="space-y-2">{children}</div>
    </section>
  );
}

export function ParserPreview({ result }: ParserPreviewProps) {
  const [showRaw, setShowRaw] = useState(false);

  const signalsByPath: SignalMap = useMemo(() => {
    const map: SignalMap = new Map();
    for (const s of result.parse_signals) {
      const list = map.get(s.field_path) ?? [];
      list.push(s);
      map.set(s.field_path, list);
    }
    return map;
  }, [result]);

  const at = (path: string) => signalsByPath.get(path);
  const skillSignals = result.parse_signals.filter((s) =>
    s.field_path.startsWith("skills["),
  );
  const flaggedSkillNames = new Set(
    skillSignals
      .filter((s) => s.severity !== "info")
      .map((s) => s.detected_value),
  );
  const errors = result.parse_signals.filter((s) => s.severity === "error");
  const warnings = result.parse_signals.filter((s) => s.severity === "warning");

  revealCounter = 0;
  const next = () => revealCounter++;

  return (
    <div>
      <div className="mb-4 flex items-center justify-between gap-4">
        <p className="text-sm text-neutral-400">
          {errors.length + warnings.length > 0 ? (
            <>
              <span className="text-red-400">
                {errors.length + warnings.length} likely{" "}
                {errors.length + warnings.length === 1
                  ? "mis-parse"
                  : "mis-parses"}
              </span>{" "}
              found — highlighted below.
            </>
          ) : (
            "No obvious mis-parses found."
          )}
        </p>
        <button
          onClick={() => setShowRaw((v) => !v)}
          className="shrink-0 rounded border border-neutral-700 px-3 py-1 font-mono text-xs text-neutral-400 transition-colors hover:border-neutral-500 hover:text-neutral-200"
        >
          {showRaw ? "hide raw" : "show raw"}
        </button>
      </div>

      {showRaw && (
        <pre className="mb-6 max-h-96 overflow-auto rounded-md border border-neutral-800 bg-neutral-950 p-4 font-mono text-xs leading-relaxed text-neutral-400">
          {JSON.stringify(result.raw, null, 2)}
        </pre>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Left: the CV as the parser read it */}
        <div>
          <h2 className="mb-3 font-mono text-xs uppercase tracking-widest text-neutral-600">
            Your CV, as extracted
          </h2>
          <div className="space-y-5 rounded-md border border-neutral-800/60 p-4">
            {result.original_sections.map((section) => (
              <section key={section.title}>
                <h3 className="mb-2 font-mono text-xs uppercase tracking-widest text-neutral-600">
                  {section.title}
                </h3>
                <div className="space-y-3">
                  {section.blocks.map((block, i) => (
                    <p
                      key={i}
                      className="whitespace-pre-wrap text-sm leading-relaxed text-neutral-400"
                    >
                      {block}
                    </p>
                  ))}
                </div>
              </section>
            ))}
          </div>
        </div>

        {/* Right: what the ATS structured out of it */}
        <div>
          <h2 className="mb-3 font-mono text-xs uppercase tracking-widest text-neutral-600">
            What the ATS sees
          </h2>
          <div className="space-y-4">
            <Card title="Contact" index={next()}>
              <Field label="name" value={result.contact.name} signals={at("contact.name")} index={next()} />
              <Field label="email" value={result.contact.email} signals={at("contact.email")} index={next()} />
              <Field label="phone" value={result.contact.phone} signals={at("contact.phone")} index={next()} />
              <Field label="location" value={result.contact.location} signals={at("contact.location")} index={next()} />
              <Field label="links" value={result.contact.websites.join("  ") || null} index={next()} />
            </Card>

            {result.summary && (
              <Card title="Summary" index={next()}>
                <p
                  className="reveal text-sm leading-relaxed text-neutral-300"
                  style={revealStyle(next())}
                >
                  {result.summary}
                </p>
              </Card>
            )}

            <Card title="Experience" index={next()}>
              {result.work_experience.map((job, i) => (
                <div
                  key={i}
                  className={i > 0 ? "border-t border-neutral-800/60 pt-3" : ""}
                >
                  <Field label="employer" value={job.employer} signals={at(`work_experience[${i}].employer`)} index={next()} />
                  <Field label="title" value={job.title} signals={at(`work_experience[${i}].title`)} index={next()} />
                  <Field
                    label="dates"
                    value={job.start_date || job.end_date ? `${job.start_date ?? "?"} → ${job.end_date ?? "?"}` : null}
                    signals={at(`work_experience[${i}].dates`)}
                    index={next()}
                  />
                  <div className="reveal" style={revealStyle(next())}>
                    <ul className="mt-1 space-y-1">
                      {job.bullets.map((b, j) => (
                        <li key={j} className="pl-3 text-sm leading-relaxed text-neutral-400">
                          <span className="-ml-3 mr-1 text-neutral-600">·</span>
                          {b}
                        </li>
                      ))}
                    </ul>
                    {at(`work_experience[${i}].bullets`)?.map((s, j) => (
                      <SignalNote key={j} signal={s} />
                    ))}
                  </div>
                </div>
              ))}
            </Card>

            <Card title="Education" index={next()}>
              {result.education.map((edu, i) => (
                <div
                  key={i}
                  className={i > 0 ? "border-t border-neutral-800/60 pt-3" : ""}
                >
                  <Field label="institution" value={edu.institution} index={next()} />
                  <Field label="degree" value={edu.degree} signals={at(`education[${i}].degree`)} index={next()} />
                  {(edu.field_of_study || at(`education[${i}].field_of_study`)) && (
                    <Field label="field" value={edu.field_of_study} signals={at(`education[${i}].field_of_study`)} index={next()} />
                  )}
                  <Field
                    label="dates"
                    value={edu.start_date || edu.end_date ? `${edu.start_date ?? "?"} → ${edu.end_date ?? "?"}` : null}
                    signals={at(`education[${i}].dates`)}
                    index={next()}
                  />
                </div>
              ))}
            </Card>

            {result.projects.length > 0 && (
              <Card title="Projects" index={next()}>
                {result.projects.map((project, i) => (
                  <div
                    key={i}
                    className={i > 0 ? "border-t border-neutral-800/60 pt-3" : ""}
                  >
                    <Field label="name" value={project.name} index={next()} />
                    {(project.start_date || project.end_date) && (
                      <Field label="dates" value={`${project.start_date ?? "?"} → ${project.end_date ?? "?"}`} index={next()} />
                    )}
                    {project.description && (
                      <p className="reveal text-sm leading-relaxed text-neutral-400" style={revealStyle(next())}>
                        {project.description}
                      </p>
                    )}
                    {project.bullets.length > 0 && (
                      <ul className="reveal space-y-1" style={revealStyle(next())}>
                        {project.bullets.map((b, j) => (
                          <li key={j} className="pl-3 text-sm leading-relaxed text-neutral-400">
                            <span className="-ml-3 mr-1 text-neutral-600">·</span>
                            {b}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </Card>
            )}

            <Card title="Skills" index={next()}>
              <div className="reveal flex flex-wrap gap-1.5" style={revealStyle(next())}>
                {result.skills_flat.map((skill) => (
                  <span
                    key={skill}
                    className={`rounded px-2 py-0.5 font-mono text-xs ${
                      flaggedSkillNames.has(skill)
                        ? "bg-red-950/50 text-red-300"
                        : "bg-neutral-900 text-neutral-300"
                    }`}
                  >
                    {skill}
                  </span>
                ))}
              </div>
              {skillSignals.length > 0 && (
                <div className="reveal mt-3 space-y-1.5 border-t border-neutral-800/60 pt-3" style={revealStyle(next())}>
                  {skillSignals.map((s, i) => (
                    <p
                      key={i}
                      className={`text-xs leading-relaxed ${s.severity === "info" ? "text-neutral-500" : "text-red-400/90"}`}
                    >
                      {s.message}
                    </p>
                  ))}
                  {/* The "why" is the same for every skill signal — say it once. */}
                  {[...new Set(skillSignals.map((s) => s.why_it_matters))].map(
                    (why) => (
                      <p key={why} className="pt-1 text-xs leading-relaxed text-neutral-500">
                        {why}
                      </p>
                    ),
                  )}
                </div>
              )}
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}
