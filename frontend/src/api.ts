export type MarkerColor = "yellow" | "pink" | "green" | "blue" | "orange";
/** A named marker color or any color as #rrggbb. */
export type SubjectColor = MarkerColor | `#${string}`;
export type CourseType = "basic" | "advanced";

export type Exam = {
  id: number;
  title: string;
  /** ISO date, e.g. 2026-12-10 */
  exam_date: string;
  topic_ids: number[];
};

export type Subject = {
  id: number;
  slug: string;
  name: string;
  color: SubjectColor;
  course_type: CourseType;
  grade_level: string;
  material_count: number;
  topic_count: number;
  topics_not_solid: number;
  exams: Exam[];
};

export type Me = { user: string; is_admin: boolean };
export type LlmStatus = { provider: string; available: boolean };
export type BasePrompt = { content: string; is_default: boolean };

export type SubjectDraft = {
  name: string;
  color: SubjectColor;
  course_type: CourseType;
};

export type MaterialKind = "notes" | "worksheet" | "exam" | "book" | "other";
export type JobStatus = "queued" | "ready" | "failed";
export type TopicRef = { id: number; title: string };

export type Material = {
  id: number;
  title: string;
  kind: MaterialKind;
  source_type: "photo" | "pdf";
  status: JobStatus;
  error: string;
  page_count: number;
  created_at: string;
  topics: TopicRef[];
  uncertain_count: number;
};

export type Reading = { index: number; read: string; alternative: string };

export type MaterialDetail = Material & {
  text: string;
  files: string[];
  uncertain: Reading[];
};

export type Spec = {
  id: number;
  title: string;
  source_url: string;
  status: JobStatus;
  error: string;
  page_count: number;
  created_at: string;
};

export type TopicStatus = "open" | "new" | "solid" | "unsure" | "weak";

export type Topic = {
  id: number;
  slug: string;
  title: string;
  spec_reference: string;
  in_specs: boolean;
  material_count: number;
  text_status: "none" | "queued" | "ready" | "failed";
  status: TopicStatus;
  last_correct: number;
  last_answered: number;
};

export type Note = {
  id: number;
  quote: string;
  question: string;
  answer: string;
  block_index: number;
  has_flashcard: boolean;
};

export type TopicDetail = Topic & {
  subject_slug: string;
  text: string;
  text_error: string;
  notes: Note[];
  materials: TopicRef[];
  position: number;
  total: number;
  previous_id: number | null;
  next_id: number | null;
};

export type QuizKind = "choice" | "text";
export type QuizResult = "correct" | "partial" | "wrong";
export type CriterionStatus = "solid" | "unsure" | "missing";

export type QuizItem = {
  position: number;
  prompt: string;
  kind: QuizKind;
  answered: boolean;
  result: QuizResult | null;
  options: string[];
  chosen: number | null;
  correct_index: number | null;
  misconception: string;
  explanation: string;
  source: string;
  instruction: string;
  word_target: number;
  answer_text: string;
  revision: number;
  criteria_feedback: { name: string; status: CriterionStatus }[];
  annotations: { quote: string; comment: string }[];
};

export type Quiz = {
  id: number;
  topic_id: number;
  topic_title: string;
  subject_slug: string;
  kind: QuizKind;
  status: "preparing" | "active" | "done" | "failed";
  error: string;
  items: QuizItem[];
};

export type QuizSummary = {
  id: number;
  topic_id: number;
  topic_title: string;
  kind: QuizKind;
  status: string;
  answered: number;
  total: number;
  results: (QuizResult | null)[];
};

export type Rating = "again" | "unsure" | "known";

export type Flashcard = {
  id: number;
  topic_id: number | null;
  topic_title: string;
  front: string;
  back: string;
  origin: "answer" | "note" | "manual";
  note_id: number | null;
  due_date: string;
  last_rating: Rating | null;
};

export type FlashcardSummary = {
  due: number;
  total: number;
  latest: Flashcard | null;
  practiced_days: string[];
  week: string[];
  intervals: Record<Rating, number>;
};

export type MockExamStatus = "queued" | "ready" | "submitted" | "corrected" | "failed";

export type MockExam = {
  id: number;
  number: number;
  subject_slug: string;
  subject_name: string;
  duration_minutes: number;
  status: MockExamStatus;
  error: string;
  created_at: string;
};

export type MockExamDetail = MockExam & {
  tasks: string;
  solution: string;
  correction: string;
  submission_files: number;
};

export type ProviderName = "fake" | "claude_cli" | "anthropic" | "openai_compatible";
export type TaskName = "ingest_material" | "explain" | "generate_questions" | "give_feedback";

export type LlmSettings = {
  env_default: ProviderName;
  default_provider: ProviderName;
  task_providers: Record<TaskName, ProviderName | null>;
  effective: Record<TaskName, ProviderName>;
  providers: { name: ProviderName; available: boolean; detail: string }[];
  calls_this_week: number;
  average_ms: number;
  usage: { task: TaskName; provider: ProviderName; calls: number; failures: number }[];
  failures: { created_at: string; operation: string; provider: ProviderName; error: string }[];
};

export type TestResult = { ok: boolean; duration_ms: number; answer: string; error: string };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isForm = init?.body instanceof FormData;
  const response = await fetch(`/api${path}`, {
    ...init,
    headers: isForm ? init?.headers : { "Content-Type": "application/json", ...init?.headers },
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
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

function files(field: string, list: File[], extra: Record<string, string> = {}): RequestInit {
  const form = new FormData();
  for (const file of list) form.append(field, file);
  for (const [key, value] of Object.entries(extra)) form.append(key, value);
  return { method: "POST", body: form };
}

const s = (slug: string) => `/subjects/${encodeURIComponent(slug)}`;

export const api = {
  me: () => request<Me>("/me"),
  llmStatus: () => request<LlmStatus>("/llm/status"),

  subjects: () => request<Subject[]>("/subjects"),
  createSubject: (draft: SubjectDraft) => request<Subject>("/subjects", json("POST", draft)),
  updateSubject: (slug: string, changes: Partial<Subject>) =>
    request<Subject>(s(slug), json("PATCH", changes)),
  addExam: (slug: string, exam: { title: string; exam_date: string }) =>
    request<Subject>(`${s(slug)}/exams`, json("POST", exam)),
  deleteExam: (id: number) => request<void>(`/exams/${id}`, json("DELETE")),
  setExamTopics: (id: number, topicIds: number[]) =>
    request<number[]>(`/exams/${id}/topics`, json("PUT", { topic_ids: topicIds })),

  materials: (slug: string) => request<Material[]>(`${s(slug)}/materials`),
  uploadMaterial: (slug: string, list: File[], topicId?: number) =>
    request<Material>(
      `${s(slug)}/materials`,
      files("upload", list, topicId ? { topic_id: String(topicId) } : {}),
    ),
  material: (id: number) => request<MaterialDetail>(`/materials/${id}`),
  materialFileUrl: (id: number, name: string) => `/api/materials/${id}/files/${name}`,
  updateMaterial: (
    id: number,
    changes: { title?: string; kind?: MaterialKind; topic_ids?: number[] },
  ) => request<MaterialDetail>(`/materials/${id}`, json("PATCH", changes)),
  updateMaterialText: (id: number, text: string) =>
    request<MaterialDetail>(`/materials/${id}/text`, json("PUT", { text })),
  resolveReading: (id: number, index: number, value: string) =>
    request<MaterialDetail>(`/materials/${id}/readings/${index}`, json("POST", { value })),
  reingestMaterial: (id: number) =>
    request<MaterialDetail>(`/materials/${id}/reingest`, json("POST")),
  deleteMaterial: (id: number) => request<void>(`/materials/${id}`, json("DELETE")),

  specs: (slug: string) => request<Spec[]>(`${s(slug)}/specs`),
  uploadSpec: (slug: string, title: string, file: File) =>
    request<Spec>(`${s(slug)}/specs`, files("upload", [file], { title })),
  linkSpec: (slug: string, title: string, url: string) => {
    const form = new FormData();
    form.append("title", title);
    form.append("url", url);
    return request<Spec>(`${s(slug)}/specs`, { method: "POST", body: form });
  },
  deleteSpec: (id: number) => request<void>(`/specs/${id}`, json("DELETE")),
  deriveTopics: (slug: string) => request<unknown>(`${s(slug)}/specs/derive-topics`, json("POST")),

  topics: (slug: string) => request<Topic[]>(`${s(slug)}/topics`),
  createTopic: (slug: string, title: string) =>
    request<Topic>(`${s(slug)}/topics`, json("POST", { title })),
  topic: (id: number) => request<TopicDetail>(`/topics/${id}`),
  regenerateTopicText: (id: number) => request<TopicDetail>(`/topics/${id}/text`, json("POST")),
  renameTopic: (id: number, title: string) =>
    request<Topic>(`/topics/${id}`, json("PATCH", { title })),
  deleteTopic: (id: number) => request<void>(`/topics/${id}`, json("DELETE")),
  askAboutPassage: (topicId: number, quote: string, question: string, blockIndex: number) =>
    request<Note>(
      `/topics/${topicId}/notes`,
      json("POST", { quote, question, block_index: blockIndex }),
    ),
  deleteNote: (id: number) => request<void>(`/notes/${id}`, json("DELETE")),
  draftFlashcard: (topicId: number, quote: string) =>
    request<{ front: string; back: string }>(`/topics/${topicId}/flashcard-draft`, json("POST", { quote })),
  createFlashcard: (topicId: number, front: string, back: string) =>
    request<{ id: number | null }>(`/topics/${topicId}/flashcards`, json("POST", { front, back })),
  noteToFlashcard: (id: number) =>
    request<{ created: boolean }>(`/notes/${id}/flashcard`, json("POST")),
  askSubject: (slug: string, question: string) =>
    request<{ answer: string }>(`${s(slug)}/ask`, json("POST", { question })),

  startQuiz: (topicId: number, kind: QuizKind) =>
    request<Quiz>(`/topics/${topicId}/quizzes`, json("POST", { kind })),
  quiz: (id: number) => request<Quiz>(`/quizzes/${id}`),
  recentQuizzes: (slug: string) => request<QuizSummary[]>(`${s(slug)}/quizzes`),
  answer: (id: number, position: number, answer: { choice?: number; text?: string }) =>
    request<QuizItem>(`/quizzes/${id}/items/${position}/answer`, json("POST", answer)),
  explainItem: (id: number, position: number) =>
    request<{ answer: string }>(`/quizzes/${id}/items/${position}/explain`, json("POST")),
  similarItem: (id: number, position: number) =>
    request<Quiz>(`/quizzes/${id}/items/${position}/similar`, json("POST")),

  flashcardSummary: (slug: string) => request<FlashcardSummary>(`${s(slug)}/flashcards/summary`),
  dueFlashcards: (slug: string) => request<Flashcard[]>(`${s(slug)}/flashcards/due`),
  reviewFlashcard: (id: number, rating: Rating) =>
    request<Flashcard>(`/flashcards/${id}/review`, json("POST", { rating })),
  updateFlashcard: (id: number, front: string, back: string) =>
    request<Flashcard>(`/flashcards/${id}`, json("PATCH", { front, back })),
  deleteFlashcard: (id: number) => request<void>(`/flashcards/${id}`, json("DELETE")),

  mockExams: (slug: string) => request<MockExam[]>(`${s(slug)}/mock-exams`),
  createMockExam: (slug: string, durationMinutes: number, topicIds: number[] = []) =>
    request<MockExam>(
      `${s(slug)}/mock-exams`,
      json("POST", { duration_minutes: durationMinutes, topic_ids: topicIds }),
    ),
  mockExam: (id: number) => request<MockExamDetail>(`/mock-exams/${id}`),
  submitMockExam: (id: number, list: File[]) =>
    request<MockExam>(`/mock-exams/${id}/submission`, files("upload", list)),

  llmSettings: () => request<LlmSettings>("/settings/llm"),
  saveLlmSettings: (
    defaultProvider: ProviderName | null,
    taskProviders: Partial<Record<TaskName, ProviderName | null>>,
  ) =>
    request<LlmSettings>(
      "/settings/llm",
      json("PUT", { default_provider: defaultProvider, task_providers: taskProviders }),
    ),
  testProvider: (provider: ProviderName) =>
    request<TestResult>("/settings/llm/test", json("POST", { provider })),
  basePrompt: () => request<BasePrompt>("/settings/base-prompt"),
  saveBasePrompt: (content: string) =>
    request<BasePrompt>("/settings/base-prompt", json("PUT", { content })),
  resetBasePrompt: () => request<BasePrompt>("/settings/base-prompt", json("DELETE")),
};

/** German message for a failed request. */
export function errorText(cause: unknown, fallback: string): string {
  if (cause instanceof ApiError) {
    if (cause.status === 502) return "Das Modell hat nicht geantwortet. Später noch einmal versuchen.";
    if (cause.status === 413) return "Die Datei ist zu groß.";
    if (cause.status === 415) return "Dieses Dateiformat wird nicht unterstützt.";
    if (cause.status === 403) return "Das darf nur die Verwaltung.";
  }
  return fallback;
}
