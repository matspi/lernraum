import type { Exam, Subject } from "./api";

const WEEKDAYS = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
const WEEKDAYS_LONG = [
  "Sonntag",
  "Montag",
  "Dienstag",
  "Mittwoch",
  "Donnerstag",
  "Freitag",
  "Samstag",
];

/** Parses an ISO date as a local calendar day (not as UTC midnight). */
function parseDay(isoDate: string): Date {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(year, month - 1, day);
}

export function daysUntil(isoDate: string, today: Date = new Date()): number {
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((parseDay(isoDate).getTime() - start.getTime()) / 86_400_000);
}

/** "Do, 10.12." */
export function formatShortDate(isoDate: string): string {
  const day = parseDay(isoDate);
  return `${WEEKDAYS[day.getDay()]}, ${day.getDate()}.${day.getMonth() + 1}.`;
}

/** "Donnerstag, 10.12." */
export function formatLongDate(isoDate: string): string {
  const day = parseDay(isoDate);
  return `${WEEKDAYS_LONG[day.getDay()]}, ${day.getDate()}.${day.getMonth() + 1}.`;
}

/** The next exam that is today or later. Exams arrive sorted by date. */
export function nextExam(subject: Subject, today: Date = new Date()): Exam | null {
  return subject.exams.find((exam) => daysUntil(exam.exam_date, today) >= 0) ?? null;
}

/** Subjects with an upcoming exam first (nearest first), the rest by name. */
export function sortByNextExam(subjects: Subject[], today: Date = new Date()): Subject[] {
  return [...subjects].sort((a, b) => {
    const examA = nextExam(a, today);
    const examB = nextExam(b, today);
    if (examA && examB) return examA.exam_date.localeCompare(examB.exam_date);
    if (examA) return -1;
    if (examB) return 1;
    return a.name.localeCompare(b.name, "de");
  });
}

export function courseTypeLabel(courseType: Subject["course_type"]): string {
  return courseType === "advanced" ? "Leistungsfach" : "Basisfach";
}
