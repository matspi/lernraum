import { useEffect, useState } from "react";

import { api, ApiError } from "../api";
import type { AppData } from "../App";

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
        Gilt für jede Anfrage an das Modell, in allen Fächern. Die Anweisung der jeweiligen
        Aufgabe wird angehängt.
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

const PROVIDER_LABELS: Record<string, string> = {
  fake: "Platzhalter, kein Modell",
  claude_cli: "Claude Code (CLI)",
};

export function SettingsPage({ data }: { data: AppData }) {
  if (!data.me?.is_admin) {
    return <div className="notice">Die Einstellungen sind nur für die Verwaltung sichtbar.</div>;
  }

  const provider = data.llm?.provider ?? "";

  return (
    <div className="page">
      <div className="page__content page__content--single">
        <p className="eyebrow">Einstellungen</p>
        <h1 className="settings-title">Modell</h1>

        <section className="section">
          <h2 className="section__title">Anbindung</h2>
          <p className="settings-connection">
            <span className={`dot${data.llm?.available ? " dot--ok" : ""}`} />
            <strong>{PROVIDER_LABELS[provider] ?? provider}</strong>
            <span>{data.llm?.available ? "erreichbar" : "nicht erreichbar"}</span>
          </p>
          <p className="hint">
            Die Anbindung wird beim Start über die Umgebungsvariable LERNRAUM_LLM_PROVIDER
            gesetzt. Umschalten in der Oberfläche ist noch nicht gebaut.
          </p>
        </section>

        <BasePromptEditor />
      </div>
    </div>
  );
}
