export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function kolkataCalendar(date: Date): Date {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);
  const year = Number(parts.find((part) => part.type === "year")?.value);
  const month = Number(parts.find((part) => part.type === "month")?.value);
  const day = Number(parts.find((part) => part.type === "day")?.value);
  return new Date(year, month - 1, day);
}

export function formatDueDate(value: string | null | undefined): string {
  if (!value) return "No due date";
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return value;
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  const today = kolkataCalendar(new Date());
  const tomorrow = new Date(today);
  tomorrow.setDate(today.getDate() + 1);
  if (date.getTime() === tomorrow.getTime()) return "Tomorrow";
  if (date.getTime() === today.getTime()) return "Today";
  return date.toLocaleDateString(undefined, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function formatBytes(size?: number | null): string {
  if (!size || size <= 0) return "";
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${Math.max(1, Math.round(size / 1024))} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export function relativeDay(value: string | null | undefined): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const start = kolkataCalendar(new Date());
  const then = kolkataCalendar(date);
  const days = Math.round((start.getTime() - then.getTime()) / 86400000);
  if (days === 0) return "Today";
  if (days === 1) return "Yesterday";
  return date.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export function clockParts(result: Record<string, unknown>): { date: string; time: string } {
  const human = typeof result.human === "string" ? result.human : "";
  const iso = typeof result.iso === "string" ? result.iso : "";
  const offset = iso.match(/([+-]\d{2}:\d{2})$/)?.[1] ?? "";
  const [day, clock] = human.split(", ").length > 2 ? splitHuman(human) : ["", human];
  const time = clock ? `${clock}${offset ? ` (UTC${offset})` : ""}` : iso;
  return { date: day || (typeof result.date === "string" ? result.date : ""), time };
}

function splitHuman(human: string): [string, string] {
  const pieces = human.split(", ");
  if (pieces.length < 3) return [human, ""];
  return [`${pieces[0]}, ${pieces[1]}`, pieces.slice(2).join(", ")];
}

export function displayAnswer(text: string): string {
  return text.replace(/^According to \[[^\]]+\],\s*/i, "").trim();
}
