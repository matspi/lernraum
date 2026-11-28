import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams } from "react-router-dom";

import type { AppData } from "../App";
import { daysUntil, nextExam, sortByNextExam } from "../dates";

const PROVIDER_LABELS: Record<string, string> = {
  fake: "Platzhalter, kein Modell",
  claude_cli: "Claude Code (CLI)",
};

function SubjectNav({ data, onNavigate }: { data: AppData; onNavigate?: () => void }) {
  const subjects = sortByNextExam(data.subjects);
  return (
    <nav className="nav" aria-label="Fächer">
      <p className="label nav__label">Fächer</p>
      {subjects.map((subject) => {
        const exam = nextExam(subject);
        return (
          <NavLink
            key={subject.slug}
            to={`/subjects/${subject.slug}`}
            className={({ isActive }) => `nav__item${isActive ? " nav__item--active" : ""}`}
            onClick={onNavigate}
          >
            <span className="stripe" data-color={subject.color} />
            <span className="nav__name">{subject.name}</span>
            {exam && <span className="nav__days">{daysUntil(exam.exam_date)} T.</span>}
          </NavLink>
        );
      })}
      <NavLink to="/" end className="nav__item nav__item--muted" onClick={onNavigate}>
        <span className="stripe stripe--plus" aria-hidden>
          +
        </span>
        <span className="nav__name">Alle Fächer</span>
      </NavLink>
    </nav>
  );
}

function Status({ data, onNavigate }: { data: AppData; onNavigate?: () => void }) {
  const provider = data.llm?.provider ?? "";
  return (
    <div className="status">
      <p className="label">Modell</p>
      <p className="status__model">
        <span className={`dot${data.llm?.available ? " dot--ok" : ""}`} />
        {PROVIDER_LABELS[provider] ?? provider}
      </p>
      {data.me?.is_admin && (
        <Link className="status__link" to="/settings" onClick={onNavigate}>
          Einstellungen
        </Link>
      )}
      <Link className="status__link" to="/demo/reading" onClick={onNavigate}>
        Testseite Markieren
      </Link>
      {data.me && (
        <p className="status__user">
          {data.me.user}
          {data.me.is_admin ? " · Verwaltung" : ""}
        </p>
      )}
    </div>
  );
}

function Wordmark() {
  return (
    <Link to="/" className="wordmark">
      <span className="wordmark__mark" aria-hidden />
      Lernraum
    </Link>
  );
}

export function AppShell({ data }: { data: AppData }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const { slug } = useParams();
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => setMenuOpen(false), [location.pathname]);

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="sidebar__top">
          <Wordmark />
          <SubjectNav data={data} />
        </div>
        <Status data={data} />
      </aside>

      <header className="topbar">
        <button
          type="button"
          className="icon-button"
          aria-label="Menü"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((open) => !open)}
        >
          <svg width="22" height="22" viewBox="0 0 22 22" fill="none" aria-hidden>
            <path d="M3 6h16M3 11h16M3 16h16" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
        </button>
        <Wordmark />
        {data.subjects.length > 0 && (
          <select
            className="subject-switch"
            aria-label="Fach wechseln"
            value={slug ?? ""}
            onChange={(event) =>
              navigate(event.target.value ? `/subjects/${event.target.value}` : "/")
            }
          >
            <option value="">Alle Fächer</option>
            {sortByNextExam(data.subjects).map((subject) => (
              <option key={subject.slug} value={subject.slug}>
                {subject.name}
              </option>
            ))}
          </select>
        )}
      </header>

      {menuOpen && (
        <div className="drawer">
          <SubjectNav data={data} onNavigate={() => setMenuOpen(false)} />
          <Status data={data} onNavigate={() => setMenuOpen(false)} />
        </div>
      )}

      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
