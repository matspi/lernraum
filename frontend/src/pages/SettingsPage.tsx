import { useCallback, useEffect, useState } from "react";

import {
  api,
  ApiError,
  type LlmSettings,
  type ProviderName,
  type TaskName,
  type TestResult,
} from "../api";
import type { AppData } from "../App";
import { ErrorText, Working } from "../components/bits";

export const PROVIDER_LABELS: Record<string, string> = {
  fake: "Platzhalter, kein Modell",
  claude_cli: "Claude Code (CLI)",
  anthropic: "Anthropic API",
  openai_compatible: "OpenAI-kompatible Schnittstelle",
};

const PROVIDER_HINTS: Record<ProviderName, string> = {
  fake: "Zum Ausprobieren der Oberfläche. Alle Antworten sind Platzhalter.",
  claude_cli: "Läuft im Container und nutzt die Anmeldung des CLI.",
  anthropic: "Direkt, mit API-Schlüssel aus LERNRAUM_ANTHROPIC_API_KEY.",
  openai_compatible: "Eigener Server oder Anbieter, mit Adresse und Schlüssel aus der Umgebung.",
};

const TASKS: { task: TaskName; label: string; hint: string }[] = [
  { task: "ingest_material", label: "Material einlesen", hint: "Fotos und Handschrift lesen, braucht Bildverständnis" },
  { task: "explain", label: "Thementexte und Erklärungen", hint: "längere Texte aus dem Material" },
  { task: "generate_questions", label: "Fragen erzeugen", hint: "alle Frageformen und Probeklausur" },
  { task: "give_feedback", label: "Antworten rückmelden", hint: "Freitext, Korrektur der Probeklausur" },
];

function ConnectionSettings() {
  const [settings, setSettings] = useState<LlmSettings | null>(null);
  const [tests, setTests] = useState<Partial<Record<ProviderName, TestResult | "running">>>({});
  const [error, setError] = useState("");

  const load = useCallback(async () => setSettings(await api.llmSettings()), []);

  useEffect(() => {
    load().catch(() => setError("Die Einstellungen konnten nicht geladen werden."));
  }, [load]);

  if (!settings) return error ? <ErrorText>{error}</ErrorText> : <Working>Lädt</Working>;

  async function save(defaultProvider: ProviderName, taskProviders: Record<TaskName, ProviderName | null>) {
    setError("");
    try {
      setSettings(await api.saveLlmSettings(defaultProvider, taskProviders));
    } catch {
      setError("Die Einstellung konnte nicht gespeichert werden.");
    }
  }

  async function test(provider: ProviderName) {
    setTests((all) => ({ ...all, [provider]: "running" }));
    const result = await api.testProvider(provider);
    setTests((all) => ({ ...all, [provider]: result }));
    await load();
  }

  return (
    <>
      <section className="section">
        <h2 className="section__title">Anbindung</h2>
        <div className="providers" role="radiogroup" aria-label="Anbindung">
          {settings.providers.map((provider) => {
            const chosen = settings.default_provider === provider.name;
            const result = tests[provider.name];
            return (
              <div key={provider.name} className={`provider${chosen ? " provider--on" : ""}`}>
                <button
                  type="button"
                  role="radio"
                  aria-checked={chosen}
                  className="provider__choose"
                  onClick={() => save(provider.name, settings.task_providers)}
                >
                  <span className="radio" aria-hidden />
                  <span className="provider__text">
                    <strong>{PROVIDER_LABELS[provider.name]}</strong>
                    <span>{PROVIDER_HINTS[provider.name]}</span>
                    <span className="provider__detail">{provider.detail}</span>
                  </span>
                  <span className="tag" data-tone={provider.available ? "green" : "none"}>
                    {provider.available ? "eingerichtet" : "nicht eingerichtet"}
                  </span>
                </button>
                <div className="provider__test">
                  <button type="button" className="text-button" disabled={result === "running"} onClick={() => test(provider.name)}>
                    Verbindung testen
                  </button>
                  {result === "running" && <Working>Testet</Working>}
                  {result && result !== "running" && (
                    <span className={result.ok ? "hint" : "form-error"}>
                      {result.ok
                        ? `Antwort nach ${(result.duration_ms / 1000).toFixed(1).replace(".", ",")} Sekunden`
                        : result.error}
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
        <p className="hint">
          Adressen, Modelle und Schlüssel kommen aus den Umgebungsvariablen des Containers. Hier wird nur gewählt, welche
          Anbindung genutzt wird. Ohne Auswahl gilt LERNRAUM_LLM_PROVIDER ({PROVIDER_LABELS[settings.env_default]}).
        </p>
        <ErrorText>{error}</ErrorText>
      </section>

      <section className="section">
        <h2 className="section__title">Aufgaben</h2>
        <p className="hint">Jede Aufgabe kann eine eigene Anbindung bekommen.</p>
        <div className="list">
          {TASKS.map(({ task, label, hint }) => (
            <div key={task} className="list-row list-row--static">
              <span className="list-row__main">
                <span className="list-row__title">{label}</span>
                <span className="list-row__meta">{hint}</span>
              </span>
              <select
                className="input input--small"
                aria-label={`Anbindung für ${label}`}
                value={settings.task_providers[task] ?? ""}
                onChange={(event) =>
                  save(settings.default_provider, {
                    ...settings.task_providers,
                    [task]: (event.target.value || null) as ProviderName | null,
                  })
                }
              >
                <option value="">wie Anbindung</option>
                {settings.providers.map((provider) => (
                  <option key={provider.name} value={provider.name}>
                    {PROVIDER_LABELS[provider.name]}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <h2 className="section__title">Betrieb</h2>
        <div className="big-number">
          <span className="big-number__value">{settings.calls_this_week}</span>
          <span className="big-number__text">
            Anfragen in dieser Woche
            {settings.calls_this_week > 0 && (
              <>
                <br />
                im Schnitt {(settings.average_ms / 1000).toFixed(1).replace(".", ",")} Sekunden
              </>
            )}
          </span>
        </div>
        <div className="list">
          {settings.usage.map((entry) => (
            <div key={`${entry.task}-${entry.provider}`} className="list-row list-row--static">
              <span className="list-row__main">
                <span className="list-row__title">{TASKS.find((t) => t.task === entry.task)?.label ?? entry.task}</span>
                <span className="list-row__meta">{PROVIDER_LABELS[entry.provider] ?? entry.provider}</span>
              </span>
              <span className="list-row__end">
                <strong>{entry.calls}</strong>
                {entry.failures > 0 && <span className="row-status row-status--error">{entry.failures} Fehler</span>}
              </span>
            </div>
          ))}
        </div>
        {settings.failures.length > 0 && (
          <div className="field">
            <p className="label">Letzte Störungen</p>
            {settings.failures.map((failure, index) => (
              <p key={index} className="failure">
                <span>
                  {failure.created_at} · {failure.operation} · {PROVIDER_LABELS[failure.provider] ?? failure.provider}
                </span>
                <span className="hint">{failure.error}</span>
              </p>
            ))}
          </div>
        )}
      </section>
    </>
  );
}

type SaveState = "idle" | "saving" | "saved" | "error";

function BasePromptEditor() {
  const [content, setContent] = useState("");
  const [stored, setStored] = useState("");
  const [isDefault, setIsDefault] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [state, setState] = useState<SaveState>("idle");
  const [message, setMessage] = useState("");

  function apply(prompt: { content: string; is_default: boolean }) {
    setContent(prompt.content);
    setStored(prompt.content);
    setIsDefault(prompt.is_default);
  }

  useEffect(() => {
    api
      .basePrompt()
      .then(apply)
      .catch(() => {
        setState("error");
        setMessage("Der Grundprompt konnte nicht geladen werden.");
      })
      .finally(() => setLoaded(true));
  }, []);

  async function run(action: () => Promise<{ content: string; is_default: boolean }>) {
    setState("saving");
    try {
      apply(await action());
      setState("saved");
    } catch (cause) {
      setState("error");
      setMessage(
        cause instanceof ApiError && cause.status === 422
          ? "Der Grundprompt ist leer oder zu lang."
          : "Der Grundprompt konnte nicht gespeichert werden.",
      );
    }
  }

  const changed = content !== stored;

  return (
    <section className="section">
      <h2 className="section__title">Grundprompt</h2>
      <p className="hint">
        Gilt für jede Anfrage an das Modell, in allen Fächern. Die Anweisung der jeweiligen Aufgabe wird angehängt.
      </p>
      <textarea
        className="textarea"
        aria-label="Grundprompt"
        value={content}
        onChange={(event) => {
          setContent(event.target.value);
          setState("idle");
        }}
        disabled={!loaded}
        spellCheck={false}
        rows={22}
      />
      <div className="actions">
        <button
          type="button"
          className="button button--primary"
          disabled={!changed || state === "saving" || !content.trim()}
          onClick={() => run(() => api.saveBasePrompt(content))}
        >
          Speichern
        </button>
        <button
          type="button"
          className="button"
          disabled={isDefault || state === "saving"}
          onClick={() => run(() => api.resetBasePrompt())}
        >
          Auf Standard zurücksetzen
        </button>
      </div>
      <p className={state === "error" ? "form-error" : "hint"} role="status">
        {state === "error" && message}
        {state === "saved" && "Gespeichert."}
        {state === "idle" && (isDefault ? "Standardtext, unverändert." : "Angepasster Text.")}
        {state === "saving" && "Speichert"}
      </p>
    </section>
  );
}

export function SettingsPage({ data }: { data: AppData }) {
  if (!data.me?.is_admin) {
    return <div className="notice">Die Einstellungen sind nur für die Verwaltung sichtbar.</div>;
  }
  return (
    <div className="page">
      <div className="page__content page__content--single">
        <p className="eyebrow">Einstellungen</p>
        <h1 className="settings-title">Modell</h1>
        <p className="hint">Gilt für alle Fächer. Nur für die Verwaltung sichtbar.</p>
        <ConnectionSettings />
        <BasePromptEditor />
      </div>
    </div>
  );
}
