const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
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
}

export interface Project {
  name: string | null;
  description: string | null;
  bullets: string[];
  url: string | null;
  start_date: string | null;
  end_date: string | null;
}

export interface SkillCategory {
  category: string | null;
  skills: string[];
}

export interface OriginalSection {
  title: string;
  blocks: string[];
}

export interface ParseSignal {
  field_path: string;
  severity: "error" | "warning" | "info";
  detected_value: string;
  message: string;
  why_it_matters: string;
}

export interface ParseResponse {
  contact: ContactInfo;
  summary: string | null;
  work_experience: WorkExperience[];
  education: Education[];
  projects: Project[];
  skill_categories: SkillCategory[];
  skills_flat: string[];
  original_sections: OriginalSection[];
  parse_signals: ParseSignal[];
  raw: Record<string, unknown>;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, init);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // non-JSON error body; keep statusText
    }
    throw new ApiError(detail, res.status);
  }
  return res.json() as Promise<T>;
}

export function getHealth(): Promise<{ status: string }> {
  return request("/health");
}

export function parseCV(file: File): Promise<ParseResponse> {
  const formData = new FormData();
  formData.append("file", file);
  return request("/parse", { method: "POST", body: formData });
}
