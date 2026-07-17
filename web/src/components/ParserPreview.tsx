"use client";

import { useMemo, useState } from "react";
import type { ParseResponse, Finding } from "@/lib/api";
import { ChangesPanel } from "@/components/ChangesPanel";
import { ContentLintPanel } from "@/components/ContentLintPanel";
import { Eyebrow } from "@/components/Eyebrow";
import { FixPanel, type ApprovedFix } from "@/components/FixFlow";
import { ScoreCard } from "@/components/ScoreCard";
import { SEVERITY_DOT, SignalNote } from "@/components/SignalNote";

/* The side-by-side parser preview: original CV text on the left, structured
   extraction on the right, mis-parses highlighted. */

interface ParserPreviewProps {
  result: ParseResponse;
  fixes: ApprovedFix[];
  onApprove: (fix: ApprovedFix) => void;
}

type SignalMap = Map<string, Finding[]>;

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
  const valueClass =
    signals && worst === "error"
      ? "rounded-sm bg-error/8 px-1 text-error"
      : signals && worst === "warning"
        ? "rounded-sm bg-warn/8 px-1 text-warn"
        : value
          ? "text-ink"
          : "text-ink-faint";
  return (
    <div className="reveal" style={revealStyle(index)}>
      <div className="flex gap-2 font-mono text-sm">
        <span className="shrink-0 text-ink-faint">{label}:</span>
        <span className={`tabular-nums ${valueClass}`}>{value ?? "—"}</span>
      </div>
      {signals?.map((s, i) => (
        <SignalNote key={i} signal={s} />
      ))}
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

function SummaryLine({ signals }: { signals: Finding[] }) {
  const errors = signals.filter((s) => s.severity === "error").length;
  const warnings = signals.filter((s) => s.severity === "warning").length;
  const infos = signals.filter((s) => s.severity === "info").length;

  if (errors + warnings === 0) {
    return (
      <p className="flex items-start gap-2 font-mono text-sm text-ink-faint">
        <span className="mt-[6px] h-2 w-2 shrink-0 rounded-full bg-good" />
        Cleanly parsed. Your formatting is doing its job.
      </p>
    );
  }

  const lead =
    errors > 0
      ? `The ATS got most of your CV — but ${errors} ${errors === 1 ? "field" : "fields"} came out wrong${warnings > 0 ? `, and ${warnings} more ${warnings === 1 ? "is" : "are"} worth a look` : ""}.`
      : `Nothing came out plainly wrong, but ${warnings} ${warnings === 1 ? "field is" : "fields are"} worth double-checking.`;

  const items: { count: number; label: string; dot: string }[] = [
    { count: errors, label: "parsed wrong", dot: "bg-error" },
    { count: warnings, label: "double-check", dot: "bg-warn" },
    {
      count: infos,
      label: infos === 1 ? "quiet note" : "quiet notes",
      dot: "bg-info",
    },
  ];

  return (
    <div>
      <p className="text-lg leading-relaxed text-ink">{lead}</p>
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1">
        {items
          .filter((item) => item.count > 0)
          .map((item) => (
            <span
              key={item.label}
              className="flex items-center gap-2 font-mono text-xs tracking-[0.02em] text-ink-soft"
            >
              <span className={`h-2 w-2 rounded-full ${item.dot}`} />
              <span className="tabular-nums">{item.count}</span> {item.label}
            </span>
          ))}
      </div>
    </div>
  );
}

export function ParserPreview({
  result,
  fixes,
  onApprove,
}: ParserPreviewProps) {
  const [showRaw, setShowRaw] = useState(false);
  const [copied, setCopied] = useState(false);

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

  const signalsByPath: SignalMap = useMemo(() => {
    const map: SignalMap = new Map();
    for (const s of result.findings) {
      const list = map.get(s.field_path) ?? [];
      list.push(s);
      map.set(s.field_path, list);
    }
    return map;
  }, [result]);

  const at = (path: string) => signalsByPath.get(path);
  const skillSignals = result.findings.filter((s) =>
    s.field_path.startsWith("skills["),
  );
  const misreadSkillNames = new Set(
    skillSignals
      .filter((s) => s.severity === "error")
      .map((s) => s.detected_value),
  );

  // Stagger the reveal animation in render order. Local to this render —
  // never module state, which React may not re-run in the order it paints.
  let revealIndex = 0;
  const next = () => revealIndex++;

  const parseFindings = result.findings.filter((f) => f.lane === "parse");
  const contentFindings = result.findings.filter((f) => f.lane === "content");
  const documentFindings = parseFindings.filter(
    (f) => f.field_path === "document",
  );

  return (
    <div>
      {/* The verdict comes first — one sentence answering "did it survive?",
          then the score, the lint, and the evidence below. */}
      <div className="mb-8 flex items-start justify-between gap-6">
        <div>
          <SummaryLine signals={parseFindings} />
          {documentFindings.map((f, i) => (
            <SignalNote key={i} signal={f} />
          ))}
        </div>
        <button
          onClick={() => setShowRaw((v) => !v)}
          data-kbd="raw"
          className="shrink-0 rounded-md border border-line-strong px-3 py-1.5 font-mono text-sm font-medium text-ink-soft transition-colors duration-120 ease-out hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base"
        >
          {showRaw ? "hide raw response" : "show raw response"}
        </button>
      </div>

      <div id="score" className="scroll-mt-6">
        {result.score && <ScoreCard score={result.score} />}
      </div>

      <div id="lint" className="scroll-mt-6">
        <ContentLintPanel findings={contentFindings} />
      </div>

      {fixes.length > 0 && <ChangesPanel fixes={fixes} />}

      {showRaw && (
        <div className="relative mb-8">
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

      <div
        id="extraction"
        className="grid scroll-mt-6 items-start gap-8 lg:grid-cols-2"
      >
        {/* Left: the CV as the parser read it */}
        <div>
          <Eyebrow>Your CV, as extracted</Eyebrow>
          <div className="space-y-6 rounded-lg border border-line bg-surface p-6">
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
                {at("summary")?.map((s, i) => (
                  <div key={i}>
                    <SignalNote signal={s} />
                    {s.lane === "content" && result.summary && (
                      <FixPanel
                        finding={s}
                        bullet={result.summary}
                        roleLabel="summary"
                        onApprove={onApprove}
                      />
                    )}
                  </div>
                ))}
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
                  <div className="reveal" style={revealStyle(next())}>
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
                    {at(`work_experience[${i}].bullets`)?.map((s, j) => {
                      const original = job.bullets.find(
                        (b) => b.slice(0, 60) === s.detected_value,
                      );
                      return (
                        <div key={j}>
                          <SignalNote signal={s} />
                          {s.lane === "content" && original && (
                            <FixPanel
                              finding={s}
                              bullet={original}
                              roleLabel={
                                job.employer || job.title || `role ${i + 1}`
                              }
                              onApprove={onApprove}
                            />
                          )}
                        </div>
                      );
                    })}
                  </div>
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
                            <span className="-ml-3 mr-1 text-ink-faint">·</span>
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
                As normalized by the parser — red means it replaced what you
                actually wrote.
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
                        ? "bg-error/8 text-error"
                        : "bg-elevated text-ink-soft"
                    }`}
                  >
                    {skill}
                  </span>
                ))}
              </div>
              {skillSignals.length > 0 && (
                <div
                  className="reveal mt-4 space-y-1.5 border-t border-line pt-4"
                  style={revealStyle(next())}
                >
                  {skillSignals.map((s, i) => (
                    <div key={i} className="flex gap-2">
                      <span
                        className={`mt-[7px] h-2 w-2 shrink-0 rounded-full ${SEVERITY_DOT[s.severity]}`}
                      />
                      <p
                        className={`text-sm leading-snug ${
                          s.severity === "error"
                            ? "text-error"
                            : "text-ink-soft"
                        }`}
                      >
                        {s.message}
                      </p>
                    </div>
                  ))}
                  {/* The "why" is the same for every skill signal — say it once. */}
                  {[...new Set(skillSignals.map((s) => s.why_it_matters))].map(
                    (why) => (
                      <p
                        key={why}
                        className="pt-1.5 text-xs leading-relaxed text-ink-faint"
                      >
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
