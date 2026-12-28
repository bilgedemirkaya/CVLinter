const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001";

// The server said why a request failed; anything else is a network failure.
export class ApiError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ApiError";
  }
}

// Mirrors api/app/models.py — keep the two in sync by hand for now.
export interface ContactInfo {
  name: string | null;
  email: string | null;
  phone: string | null;
  location: string | null;
  websites: string[];
}

export interface WorkExperience {
  employer: string | null;
  title: string | null;
  start_date: string | null;
  end_date: string | null; // "Present" for current roles
  bullets: string[];
}

export interface Education {
  institution: string | null;
  degree: string | null;
  field_of_study: string | null;
  start_date: string | null;
  end_date: string | null;
  line: string | null; // the entry as the candidate wrote it, dates removed
}

export interface Project {
  name: string | null;
  description: string | null;
  bullets: string[];
  url: string | null;
  start_date: string | null;
  end_date: string | null;
}

// One finding engine, two lanes: "parse" findings are mis-parses and feed
// the score; "content" findings (Phase 2) are lint and never touch it.
export interface Finding {
  lane: "parse" | "content";
  rule: string; // always a rule id from the server catalog (api/app/rules.py)
  field_path: string;
  severity: "error" | "warning" | "info";
  detected_value: string;
  message: string;
  affects_single_item: boolean;
  // From the server's rule catalog (api/app/rules.py): what a good version
  // of this line looks like.
  fix_hint: string | null;
  // Only for problems with one right answer (a typo, a leading "I"):
  // replace the first `find` in the line with `replace`.
  quick_fix: QuickFix | null;
}

export interface QuickFix {
  find: string;
  replace: string;
}

export interface Deduction {
  field_path: string;
  severity: "error" | "warning" | "info";
  points: number;
  message: string;
}

export interface SectionScore {
  section: string;
  score: number;
  weight: number;
  deductions: Deduction[];
}

export interface ParseScore {
  overall: number;
  sections: SectionScore[];
  advisories: string[];
  method_version: string;
}

// Read from the CV for the pay check; the estimate itself runs in the
// browser (see lib/pay.ts).
export interface PayInputs {
  years_experience: number | null;
  country_code: string | null;
  city: string | null;
  us_state: string | null; // two-letter code, only for the US
}

export interface ParseResponse {
  contact: ContactInfo;
  summary: string | null;
  work_experience: WorkExperience[];
  education: Education[];
  projects: Project[];
  skills_flat: string[];
  findings: Finding[];
  pay_inputs: PayInputs;
  score: ParseScore | null;
  // which parser read the file: Affinda, or our backup reader when
  // Affinda was unavailable
  reader: Reader;
  raw: Record<string, unknown>;
}

export type Reader = "affinda" | "own";

// Fly stops the API machine when idle and cold-starts it on the next
// request; if that request is itself slow (an Anthropic call in /match,
// say), the wake-up plus the call can outrun the proxy and come back as a
// 502. One retry after a short delay covers that without surfacing a cold
// server as a broken button. Confirmed live 2026-08-01.
const TRANSIENT_STATUSES = new Set([502, 503, 504]);

async function fetchWithRetry(
  url: string,
  init?: RequestInit,
): Promise<Response> {
  const res = await fetch(url, init);
  if (!TRANSIENT_STATUSES.has(res.status)) return res;
  await new Promise((resolve) => setTimeout(resolve, 1200));
  return fetch(url, init);
}

// The server's own message when it sent one, else the HTTP status text.
async function apiError(res: Response): Promise<ApiError> {
  let detail = res.statusText;
  try {
    const body = await res.json();
    if (typeof body.detail === "string") detail = body.detail;
  } catch {
    // non-JSON error body; keep statusText
  }
  return new ApiError(detail);
}

async function send(path: string, init: RequestInit): Promise<Response> {
  const res = await fetchWithRetry(`${API_URL}${path}`, init);
  if (!res.ok) throw await apiError(res);
  return res;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const res = await send(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json() as Promise<T>;
}

// "This problem is wrong": the check's id and which reader read the CV,
// never the line. Best effort: a lost report changes nothing for the user.
export async function flagFinding(rule: string, reader: Reader): Promise<void> {
  await send("/flag", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rule, reader }),
  });
}

export async function parseCV(file: File): Promise<ParseResponse> {
  const formData = new FormData();
  formData.append("file", file);
  const res = await send("/parse", { method: "POST", body: formData });
  return res.json() as Promise<ParseResponse>;
}

// One approved change: the exact original text and its replacement. Also
// the shape /export and /export/preview take, and the key inline editing
// matches on (see the preview's data-source).
export interface ApprovedFix {
  where: string; // role label, "summary", "skills", "contact", …
  rule: string; // the rule it answers, or "edited" / "added"
  original: string;
  revised: string;
}

// A finding's stable identity, for the session-only ignore set.
export function findingKey(finding: Finding): string {
  return `${finding.rule}|${finding.field_path}|${finding.detected_value}`;
}

// raw stays in: the skills section renders from the CV's own raw text,
// never the normalized skill list. Findings and score aren't needed.
function slimForExport(cv: ParseResponse): ParseResponse {
  return { ...cv, findings: [], score: null };
}

// Bullet order per entry (role or project label): the original bullet
// texts in the wanted order. Entries not named keep the CV's order.
export type BulletOrder = Record<string, string[]>;

// What /export and /export/preview both take: the same inputs, so the
// preview can never drift from the download.
function exportBody(
  cv: ParseResponse,
  fixes: ApprovedFix[],
  sectionOrder: string[],
  bulletOrder: BulletOrder,
) {
  return {
    cv: slimForExport(cv),
    fixes,
    section_order: sectionOrder,
    bullet_order: bulletOrder,
  };
}

export async function exportCV(
  cv: ParseResponse,
  fixes: ApprovedFix[],
  sectionOrder: string[],
  bulletOrder: BulletOrder,
): Promise<Blob> {
  const res = await send("/export", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(exportBody(cv, fixes, sectionOrder, bulletOrder)),
  });
  return res.blob();
}

// The export document for the report's preview pane. Same server builder
// AND same fit step as the PDF, so the preview cannot drift from the
// download; geometry lets the pane draw true A4 page edges.
export interface PreviewResponse {
  html: string;
  pages: number;
  target_pages: number; // the source CV's own page count
  sections: string[]; // rendered order, for the move controls
  sheet_width_px: number;
  vmargin_px: number;
  page_content_px: number;
}

export function previewCV(
  cv: ParseResponse,
  fixes: ApprovedFix[],
  sectionOrder: string[],
  bulletOrder: BulletOrder,
): Promise<PreviewResponse> {
  return postJson(
    "/export/preview",
    exportBody(cv, fixes, sectionOrder, bulletOrder),
  );
}

// Contact form delivery. The server relays the message and stores nothing;
// an unconfigured server says so (503) rather than dropping it silently.
export function sendFeedback(body: {
  name: string;
  email: string;
  message: string;
  trap: string;
}): Promise<{ sent: boolean }> {
  return postJson("/feedback", body);
}

// Job post match: each thing the post asks for, sorted into a group, with
// the CV lines that back it up.
export type MatchStatus = "have" | "listed" | "close" | "missing";

export interface CVLine {
  index: number;
  kind: "work" | "skill" | "summary";
  where: string;
  text: string;
}

export interface MatchedAsk {
  ask: string;
  required: boolean;
  status: MatchStatus;
  lines: CVLine[];
  similar: string | null;
  note: string;
  next_step: string | null; // null when they have it or no step fits
}

// Pay the job post states. Only present when the post names numbers.
export interface PostedPay {
  stated: boolean;
  low: number;
  high: number;
  currency: string;
  period: "year" | "month" | "day" | "hour";
}

// One change to aim the CV at this job. None of them adds words.
export interface TailorStep {
  kind: "move-up" | "cut" | "ask";
  where: string; // entry label, as fixes and bullet order key it
  title: string;
  reason: string;
  order: string[]; // move-up: original bullet texts, new order
  source: string | null; // the line it is about (move: the new first line)
}

// What the post says about the job itself, checked against its text.
export interface JobFacts {
  country_code: string | null;
  city: string | null;
  us_state: string | null; // two-letter code, only for US jobs
  years: number | null; // stated, or implied by the title's level
  work_mode: string | null; // "Remote", "Hybrid, 3 days a week in office"
  title: string | null; // the job's title, as the post writes it
  level: string;
}

// Shown when recruiter tools filtering on the latest title could miss you.
export interface TitleCheck {
  cv_title: string;
  job_title: string;
  reason: string; // "a different kind of role" | "a more junior title"
}

export interface JobMatch {
  asks: MatchedAsk[];
  have: number;
  listed: number;
  close: number;
  missing: number;
  readiness: number; // 0 to 10, worked out from the table, never by the model
  posted_pay: PostedPay | null;
  tailoring: TailorStep[];
  job: JobFacts;
  title_check: TitleCheck | null;
  // the job is a different line of work from the CV's, when it is one
  field_change: FieldChange | null;
  method_version: string;
}

export interface FieldChange {
  is_change: boolean;
  from_field: string;
  to_field: string;
}

// With fixes, the CV is compared as the user edited it; the profile fits
// the next steps to their level and the kind of role they want.
export function matchJob(
  result: ParseResponse,
  jdText: string,
  fixes: ApprovedFix[],
  profile: Profile,
): Promise<JobMatch> {
  return postJson("/match", { jd_text: jdText, result, fixes, profile });
}

// Likely interview questions for a finished match: each points at a CV line
// the job cares about, or sets a scenario for a gap. Never an answer.
export interface InterviewQuestion {
  kind: "dig-in" | "scenario";
  ask: string;
  question: string;
  checking: string;
  line: CVLine | null;
}

// The sample report's job match, built once by
// api/scripts/build_sample_match.py, so /sample spends no AI call per visit.
export interface SampleMatch {
  jd_text: string;
  match: JobMatch;
  questions: InterviewQuestion[];
}

export function interviewQuestions(
  result: ParseResponse,
  jdText: string,
  match: JobMatch,
  fixes: ApprovedFix[],
  profile: Profile,
): Promise<{ questions: InterviewQuestion[] }> {
  return postJson("/match/questions", {
    jd_text: jdText,
    result,
    asks: match.asks,
    fixes,
    profile,
  });
}

// What the candidate tells us before the report. Unset means the checks
// don't assume a level or a role.
export type Level = "junior" | "mid" | "senior" | "staff";
export type TargetRole =
  "frontend" | "backend" | "fullstack" | "mobile" | "ml" | "devops";

export interface Profile {
  level: Level | null;
  role: TargetRole | null;
}

// Re-judge the report for new answers. Only the rules that read them are
// recomputed, from the parse the browser already holds: no new parse.
export function recheck(
  result: ParseResponse,
  profile: Profile,
): Promise<Finding[]> {
  return postJson("/recheck", { result, profile });
}

// One-line re-evaluation for the inline rewrite loop: the same
// deterministic bullet rules the report runs, on the text just typed.
export interface LineHit {
  rule: string;
  severity: string;
  message: string;
}

export interface LineLintResponse {
  hits: LineHit[];
  // the rules the one-line check ran: anything else it can't judge
  checked: string[];
  has_metric: boolean;
}

export function lintLine(
  text: string,
  kind: "bullet" | "summary",
  skills: string[],
): Promise<LineLintResponse> {
  return postJson("/lint/line", { text, kind, skills });
}
