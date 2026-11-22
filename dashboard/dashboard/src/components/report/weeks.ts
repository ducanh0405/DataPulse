// ISO weeks (Monday to Sunday) for the week selector. Pure, so the year boundary is tested.
const DAY = 86400000;

function isoWeek(monday: Date): string {
  const thursday = new Date(monday.getTime() + 3 * DAY); // the Thursday decides the ISO year
  const year = thursday.getUTCFullYear();
  const week = Math.floor((thursday.getTime() - Date.UTC(year, 0, 1)) / DAY / 7) + 1;
  return `${year}-W${String(week).padStart(2, '0')}`;
}

/** `count` weeks, newest first, starting with the week whose Monday is `monday` (`YYYY-MM-DD`). */
export function recentWeeks(monday: string, count: number): string[] {
  const start = new Date(`${monday}T00:00:00Z`).getTime();
  return Array.from({ length: count }, (_, i) => isoWeek(new Date(start - i * 7 * DAY)));
}
