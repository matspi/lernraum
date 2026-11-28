import { api, type Material } from "../../api";

/**
 * Photos of one upload belong together (several pages of a notebook entry) and become
 * one material. Each PDF becomes a material of its own.
 */
export async function uploadFiles(slug: string, files: File[], topicId?: number): Promise<Material[]> {
  const pdfs = files.filter((file) => file.name.toLowerCase().endsWith(".pdf"));
  const images = files.filter((file) => !file.name.toLowerCase().endsWith(".pdf"));
  const created: Material[] = [];
  if (images.length > 0) created.push(await api.uploadMaterial(slug, images, topicId));
  for (const pdf of pdfs) created.push(await api.uploadMaterial(slug, [pdf], topicId));
  return created;
}

export const KIND_LABELS = {
  notes: "Mitschrieb",
  worksheet: "Arbeitsblatt",
  exam: "Klausur",
  book: "Buch",
  other: "Sonstiges",
} as const;

export const KIND_FILTER_LABELS = {
  notes: "Mitschriebe",
  worksheet: "Arbeitsblätter",
  exam: "Klausuren",
  book: "Buch",
  other: "Sonstiges",
} as const;

/** "heute", "gestern" or "Do, 26.11." for an SQLite UTC timestamp. */
export function uploadDay(createdAt: string): string {
  const date = new Date(createdAt.replace(" ", "T") + "Z");
  const today = new Date();
  const days = Math.round(
    (new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime() -
      new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()) /
      86_400_000,
  );
  if (days === 0) return "heute";
  if (days === 1) return "gestern";
  const weekday = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"][date.getDay()];
  return `${weekday}, ${date.getDate()}.${date.getMonth() + 1}.`;
}
