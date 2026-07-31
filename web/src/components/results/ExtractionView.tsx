"use client";

import { useMemo, useState } from "react";
import type { Finding, ParseResponse } from "@/lib/api";
import { Eyebrow } from "@/components/Eyebrow";

/* The receipts view: your CV side-by-side with what the parser extracted,
   mis-read fields highlighted. Collapsed by default — the worklist carries
   the actionable findings; this is where you verify them. */

function revealStyle(index: number) {
  return { animationDelay: `${Math.min(index * 0.08, 1.5)}s` };
}

function Field({
  label,
  value,
  signals,
  index,
}: {
  label: string;
  value: string | null;
  signals?: Finding[];
  index: number;
}) {
  const worst = signals?.reduce(
    (acc, s) =>
      s.severity === "error" || acc === "error"
        ? "error"
        : s.severity === "warning" || acc === "warning"
          ? "warning"
          : acc,
    "info" as Finding["severity"],
  );
  // The editor language: mis-read values get their severity squiggle.
  const valueClass =
    signals && worst === "error"
      ? "text-ink underline decoration-error decoration-wavy underline-offset-4"
      : signals && worst === "warning"
        ? "text-ink underline decoration-warn decoration-wavy underline-offset-4"
        : value
          ? "text-ink"
          : "text-ink-faint";
  return (
    <div className="reveal" style={revealStyle(index)}>
      <div className="flex gap-2 font-mono text-sm">
        <span className="shrink-0 text-ink-faint">{label}:</span>
        <span className={`tabular-nums ${valueClass}`}>{value ?? "·"}</span>
      </div>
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
      className="reveal rounded-lg border border-line bg-surface p-6"
      style={revealStyle(index)}
    >
      <Eyebrow>{title}</Eyebrow>
      <div className="space-y-2">{children}</div>
    </section>
  );
}

export function ExtractionView({ result }: { result: ParseResponse }) {
  const [expanded, setExpanded] = useState(false);
  const [showRaw, setShowRaw] = useState(false);
  const [copied, setCopied] = useState(false);

  const signalsByPath = useMemo(() => {
    const map = new Map<string, Finding[]>();
    for (const s of result.findings) {
      const list = map.get(s.field_path) ?? [];
      list.push(s);
      map.set(s.field_path, list);
    }
    return map;
  }, [result]);

  const at = (path: string) => signalsByPath.get(path);
  const misreadSkillNames = useMemo(
    () =>
      new Set(
        result.findings
          .filter(
            (s) => s.field_path.startsWith("skills[") && s.severity === "error",
          )
          .map((s) => s.detected_value),
      ),
    [result],
  );

  async function copyRaw() {
    const json = JSON.stringify(result.raw, null, 2);
    try {
      await navigator.clipboard.writeText(json);
    } catch {
      // Clipboard API needs focus + permission; fall back to a hidden textarea.
      const textarea = document.createElement("textarea");
      textarea.value = json;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  let revealIndex = 0;
  const next = () => revealIndex++;

  return (
    <section className="mb-8 rounded-lg border border-line bg-surface p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Eyebrow>Full extraction</Eyebrow>
          <p className="text-sm leading-relaxed text-ink-soft">
            Your CV next to everything the parser extracted, mis-reads in red.
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-3">
          <button
            onClick={() => setExpanded((v) => !v)}
            className="rounded-md border border-line-strong px-3 py-1.5 font-mono text-sm font-medium text-ink-soft transition-colors duration-120 ease-out hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base"
          >
            {expanded ? "hide extraction" : "view full extraction"}
          </button>
          <button
            onClick={() => setShowRaw((v) => !v)}
            data-kbd="raw"
            className="font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {showRaw ? "hide raw json" : "raw json"}
          </button>
        </div>
      </div>

      {showRaw && (
        <div className="relative mt-4">
          <button
            onClick={copyRaw}
            className="absolute right-3 top-3 rounded-md border border-line-strong bg-surface px-3 py-1 font-mono text-xs font-medium text-ink-soft transition-colors duration-120 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {copied ? "copied" : "copy json"}
          </button>
          <pre className="max-h-96 overflow-auto rounded-md border border-line bg-elevated p-4 font-mono text-sm leading-relaxed text-ink-soft">
            {JSON.stringify(result.raw, null, 2)}
          </pre>
        </div>
      )}

      {expanded && (
        <div className="mt-6 grid items-start gap-8 lg:grid-cols-2">
          {/* Left: the CV as the parser read it */}
          <div>
            <Eyebrow>Your CV, as extracted</Eyebrow>
            <div className="space-y-6 rounded-lg border border-line bg-elevated p-6">
              {result.original_sections.map((section) => (
                <section key={section.title}>
                  <h4 className="mb-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
                    {section.title}
                  </h4>
                  <div className="space-y-3">
                    {section.blocks.map((block, i) => (
                      <p
                        key={i}
                        className="whitespace-pre-wrap text-sm leading-relaxed text-ink-soft"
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
            <Eyebrow>What the ATS sees</Eyebrow>
            <div className="space-y-4">
              <Card title="Contact" index={next()}>
                <Field
                  label="name"
                  value={result.contact.name}
                  signals={at("contact.name")}
                  index={next()}
                />
                <Field
                  label="email"
                  value={result.contact.email}
                  signals={at("contact.email")}
                  index={next()}
                />
                <Field
                  label="phone"
                  value={result.contact.phone}
                  signals={at("contact.phone")}
                  index={next()}
                />
                <Field
                  label="location"
                  value={result.contact.location}
                  signals={at("contact.location")}
                  index={next()}
                />
                <Field
                  label="links"
                  value={result.contact.websites.join("  ") || null}
                  index={next()}
                />
              </Card>

              {result.summary && (
                <Card title="Summary" index={next()}>
                  <p
                    className="reveal text-sm leading-relaxed text-ink-soft"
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
                    className={i > 0 ? "border-t border-line pt-4" : ""}
                  >
                    <Field
                      label="employer"
                      value={job.employer}
                      signals={at(`work_experience[${i}].employer`)}
                      index={next()}
                    />
                    <Field
                      label="title"
                      value={job.title}
                      signals={at(`work_experience[${i}].title`)}
                      index={next()}
                    />
                    <Field
                      label="dates"
                      value={
                        job.start_date || job.end_date
                          ? `${job.start_date ?? "?"} → ${job.end_date ?? "?"}`
                          : null
                      }
                      signals={at(`work_experience[${i}].dates`)}
                      index={next()}
                    />
                    <ul className="mt-1.5 space-y-1.5">
                      {job.bullets.map((b, j) => (
                        <li
                          key={j}
                          className="pl-3 text-sm leading-relaxed text-ink-soft"
                        >
                          <span className="-ml-3 mr-1 text-ink-faint">·</span>
                          {b}
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </Card>

              <Card title="Education" index={next()}>
                {result.education.map((edu, i) => (
                  <div
                    key={i}
                    className={i > 0 ? "border-t border-line pt-4" : ""}
                  >
                    <Field
                      label="institution"
                      value={edu.institution}
                      signals={at(`education[${i}].institution`)}
                      index={next()}
                    />
                    <Field
                      label="degree"
                      value={edu.degree}
                      signals={at(`education[${i}].degree`)}
                      index={next()}
                    />
                    {(edu.field_of_study ||
                      at(`education[${i}].field_of_study`)) && (
                      <Field
                        label="field"
                        value={edu.field_of_study}
                        signals={at(`education[${i}].field_of_study`)}
                        index={next()}
                      />
                    )}
                    <Field
                      label="dates"
                      value={
                        edu.start_date || edu.end_date
                          ? `${edu.start_date ?? "?"} → ${edu.end_date ?? "?"}`
                          : null
                      }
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
                      className={i > 0 ? "border-t border-line pt-4" : ""}
                    >
                      <Field label="name" value={project.name} index={next()} />
                      {(project.start_date || project.end_date) && (
                        <Field
                          label="dates"
                          value={`${project.start_date ?? "?"} → ${project.end_date ?? "?"}`}
                          index={next()}
                        />
                      )}
                      {project.description && (
                        <p
                          className="reveal text-sm leading-relaxed text-ink-soft"
                          style={revealStyle(next())}
                        >
                          {project.description}
                        </p>
                      )}
                      {project.bullets.length > 0 && (
                        <ul
                          className="reveal space-y-1.5"
                          style={revealStyle(next())}
                        >
                          {project.bullets.map((b, j) => (
                            <li
                              key={j}
                              className="pl-3 text-sm leading-relaxed text-ink-soft"
                            >
                              <span className="-ml-3 mr-1 text-ink-faint">
                                ·
                              </span>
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
                <p className="text-xs leading-relaxed text-ink-faint">
                  As normalized by the parser. Red means it replaced what you
                  wrote.
                </p>
                <div
                  className="reveal flex flex-wrap gap-1.5"
                  style={revealStyle(next())}
                >
                  {result.skills_flat.map((skill) => (
                    <span
                      key={skill}
                      className={`rounded-sm px-2 py-0.5 font-mono text-xs ${
                        misreadSkillNames.has(skill)
                          ? "bg-surface text-ink underline decoration-error decoration-wavy underline-offset-4"
                          : "bg-surface text-ink-soft"
                      }`}
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </Card>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
