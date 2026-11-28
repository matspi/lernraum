import { useCallback, useEffect, useState } from "react";
import { Route, Routes } from "react-router-dom";

import { api, ApiError, type LlmStatus, type Me, type Subject } from "./api";
import { AppShell } from "./components/AppShell";
import { FlashcardsPage } from "./pages/FlashcardsPage";
import { MockExamPage, MockExamPrintPage } from "./pages/MockExamPage";
import { QuizPage } from "./pages/QuizPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SubjectPage } from "./pages/SubjectPage";
import { SubjectSettingsPage } from "./pages/SubjectSettingsPage";
import { SubjectsPage } from "./pages/SubjectsPage";
import { TopicPage } from "./pages/TopicPage";

export type AppData = {
  me: Me | null;
  llm: LlmStatus | null;
  subjects: Subject[];
  reloadSubjects: () => Promise<void>;
};

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [llm, setLlm] = useState<LlmStatus | null>(null);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reloadSubjects = useCallback(async () => {
    const [subjectList, status] = await Promise.all([api.subjects(), api.llmStatus()]);
    setSubjects(subjectList);
    setLlm(status);
  }, []);

  useEffect(() => {
    Promise.all([api.me(), api.llmStatus(), api.subjects()])
      .then(([meResult, llmResult, subjectsResult]) => {
        setMe(meResult);
        setLlm(llmResult);
        setSubjects(subjectsResult);
      })
      .catch((cause: unknown) => {
        if (cause instanceof ApiError && cause.status === 401) {
          setError("Keine Anmeldung erkannt. Die App erwartet den Benutzer vom Reverse Proxy.");
        } else {
          setError("Der Server ist nicht erreichbar.");
        }
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="notice">Lädt</div>;
  if (error) return <div className="notice notice--error">{error}</div>;

  const data: AppData = { me, llm, subjects, reloadSubjects };

  return (
    <Routes>
      {/* Focus mode: no sidebar, nothing but the task. */}
      <Route path="quizzes/:id" element={<QuizPage />} />
      <Route path="subjects/:slug/flashcards" element={<FlashcardsPage />} />
      <Route path="mock-exams/:id/print" element={<MockExamPrintPage />} />

      <Route element={<AppShell data={data} />}>
        <Route index element={<SubjectsPage data={data} />} />
        <Route path="subjects/:slug" element={<SubjectPage data={data} />} />
        <Route path="subjects/:slug/settings" element={<SubjectSettingsPage data={data} />} />
        <Route path="topics/:id" element={<TopicPage />} />
        <Route path="mock-exams/:id" element={<MockExamPage />} />
        <Route path="settings" element={<SettingsPage data={data} />} />
        <Route path="*" element={<div className="notice">Diese Seite gibt es nicht.</div>} />
      </Route>
    </Routes>
  );
}
