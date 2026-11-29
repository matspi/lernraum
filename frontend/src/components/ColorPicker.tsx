import { useEffect, useRef, useState, type CSSProperties } from "react";

import type { MarkerColor, SubjectColor } from "../api";

const PRESETS: { value: MarkerColor; label: string }[] = [
  { value: "yellow", label: "Gelb" },
  { value: "pink", label: "Pink" },
  { value: "green", label: "Grün" },
  { value: "blue", label: "Blau" },
  { value: "orange", label: "Orange" },
];

function isCustom(color: SubjectColor): color is `#${string}` {
  return color.startsWith("#");
}

/**
 * Attributes that give an element the subject color as --marker.
 * Named colors come from the design tokens, custom ones are set inline.
 */
export function colorAttrs(color: SubjectColor): { "data-color"?: string; style?: CSSProperties } {
  if (isCustom(color)) return { style: { "--marker": color } as CSSProperties };
  return { "data-color": color };
}

/** The current value of a named marker color, as #rrggbb for the native color input. */
function resolve(color: SubjectColor): string {
  if (isCustom(color)) return color;
  const value = getComputedStyle(document.documentElement).getPropertyValue(`--marker-${color}`).trim();
  return /^#[0-9a-f]{6}$/i.test(value) ? value.toLowerCase() : "#000000";
}

/**
 * The five marker colors plus a free color. The free color is committed after the
 * learner has stopped moving the picker for a moment, so dragging does not send a
 * request for every step.
 */
export function ColorPicker({ value, onChange }: { value: SubjectColor; onChange: (color: SubjectColor) => void }) {
  const [draft, setDraft] = useState<SubjectColor>(value);
  const timer = useRef(0);

  useEffect(() => setDraft(value), [value]);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  function pickCustom(color: string) {
    const next = color.toLowerCase() as `#${string}`;
    setDraft(next);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => onChange(next), 400);
  }

  const custom = isCustom(draft);
  return (
    <div className="swatches" role="radiogroup" aria-label="Farbe">
      {PRESETS.map((preset) => (
        <button
          key={preset.value}
          type="button"
          role="radio"
          aria-checked={draft === preset.value}
          aria-label={preset.label}
          data-color={preset.value}
          className={`swatch${draft === preset.value ? " swatch--on" : ""}`}
          onClick={() => {
            window.clearTimeout(timer.current);
            setDraft(preset.value);
            onChange(preset.value);
          }}
        />
      ))}
      <label
        className={`swatch swatch--custom${custom ? " swatch--on swatch--filled" : ""}`}
        {...(custom ? colorAttrs(draft) : {})}
        title="Eigene Farbe"
      >
        <input
          type="color"
          className="swatch__input"
          aria-label="Eigene Farbe"
          value={resolve(draft)}
          onChange={(event) => pickCustom(event.target.value)}
        />
        {!custom && (
          <svg width="18" height="18" viewBox="0 0 16 16" fill="none" aria-hidden>
            <path d="M8 3v10M3 8h10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
        )}
      </label>
    </div>
  );
}
