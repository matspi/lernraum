import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";

import { api, type Subject, type Topic } from "../api";
import type { AppData } from "../App";
import { courseTypeLabel, daysUntil, formatShortDate, nextExam } from "../dates";
import { MaterialTab } from "./subject/MaterialTab";
import { PracticeTab } from "./subject/PracticeTab";
import { PrepareTab } from "./subject/PrepareTab";
import { colorAttrs } from "../components/ColorPicker";

export type Tab = "prepare" | "material" | "practice";
const TABS: Tab[] = ["prepare", "material", "practice"];

export type TabProps = {
  data: AppData;
  subject: Subject;
  topics: Topic[];
  reloadTopics: () => Promise<void>;
  showTab: (tab: Tab) => void;
  /** Subject header and tab bar; each tab renders it at the top of its main column. */
  header: ReactNode;
};

export function SubjectPage({ data }: { data: AppData }) {
  const { slug = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const requested = params.get("tab") as Tab;
  const tab: Tab = TABS.includes(requested) ? requested : "prepare";
  const subject = data.subjects.find((candidate) => candidate.slug === slug);
  const [topics, setTopics] = useState<Topic[]>([]);
  const { reloadSubjects } = data;

  const reloadTopics = useCallback(async () => {
    if (!slug) return;
    const [list] = await Promise.all([api.topics(slug), reloadSubjects()]);
    setTopics(list);
  }, [slug, reloadSubjects]);

  useEffect(() => {
    setTopics([]);
    reloadTopics().catch(() => undefined);
  }, [reloadTopics]);

  if (!subject) return <div className="notice">Dieses Fach gibt es nicht.</div>;

  const exam = nextExam(subject);
  const labels: Record<Tab, string> = {
    prepare: "Vorbereitung",
    material: `Material · ${subject.material_count}`,
    practice: "Üben",
  };
  const showTab = (next: Tab) => setParams(next === "prepare" ? {} : { tab: next });

  const header = (
    <>
      <header className="subject-head">
        <div>
          <h1 className="marker-title marker-title--page" {...colorAttrs(subject.color)}>
            <span>{subject.name}</span>
          </h1>
          <p className="subject-head__meta">
            {[courseTypeLabel(subject.course_type), subject.grade_level].filter(Boolean).join(" · ")}
            {" · "}
            <Link className="link" to={`/subjects/${subject.slug}/settings`}>
              Fach einrichten
            </Link>
          </p>
        </div>
        {exam && (
          <div className="countdown">
            <div className="countdown__text">
              <strong>{exam.title}</strong>
              <span>{formatShortDate(exam.exam_date)} · Tage bis dahin</span>
            </div>
            <span className="countdown__number">{daysUntil(exam.exam_date)}</span>
          </div>
        )}
      </header>
      <div className="tabs" role="tablist">
        {TABS.map((entry) => (
          <button
            key={entry}
            type="button"
            role="tab"
            aria-selected={tab === entry}
            className={`tabs__tab${tab === entry ? " tabs__tab--on" : ""}`}
            onClick={() => showTab(entry)}
          >
            {labels[entry]}
          </button>
        ))}
      </div>
    </>
  );

  const props: TabProps = { data, subject, topics, reloadTopics, showTab, header };

  return (
    <div className="page" key={subject.slug}>
      {tab === "prepare" && <PrepareTab {...props} />}
      {tab === "material" && <MaterialTab {...props} />}
      {tab === "practice" && <PracticeTab {...props} />}
    </div>
  );
}
