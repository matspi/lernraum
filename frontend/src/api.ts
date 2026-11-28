export type MarkerColor = "yellow" | "pink" | "green" | "blue" | "orange";
export type CourseType = "basic" | "advanced";

export type Exam = {
  id: number;
  title: string;
  /** ISO date, e.g. 2026-12-10 */
  exam_date: string;
};

export type Subject = {
  id: number;
  slug: string;
  name: string;
  color: MarkerColor;
  course_type: CourseType;
  grade_level: string;
  material_count: number;
  exams: Exam[];
};

export type Me = { user: string; is_admin: boolean };
export type LlmStatus = { provider: string; available: boolean };
export type BasePrompt = { content: string; is_default: boolean };

export type SubjectDraft = {
  name: string;
  color: MarkerColor;
  course_type: CourseType;
};

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // Body is not JSON, keep the status text.
    }
    throw new ApiError(response.status, detail);
  }
  return (await response.json()) as T;
}

export const api = {
  me: () => request<Me>("/me"),
  llmStatus: () => request<LlmStatus>("/llm/status"),
  subjects: () => request<Subject[]>("/subjects"),
  createSubject: (draft: SubjectDraft) =>
    request<Subject>("/subjects", { method: "POST", body: JSON.stringify(draft) }),
  addExam: (slug: string, exam: { title: string; exam_date: string }) =>
    request<Subject>(`/subjects/${encodeURIComponent(slug)}/exams`, {
      method: "POST",
      body: JSON.stringify(exam),
    }),
  basePrompt: () => request<BasePrompt>("/settings/base-prompt"),
  saveBasePrompt: (content: string) =>
    request<BasePrompt>("/settings/base-prompt", {
      method: "PUT",
      body: JSON.stringify({ content }),
    }),
  resetBasePrompt: () => request<BasePrompt>("/settings/base-prompt", { method: "DELETE" }),
};
