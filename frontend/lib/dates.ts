/** Shift an ISO date (YYYY-MM-DD) by whole days, in UTC to avoid DST/time-zone drift. */
export function shiftIsoDate(iso: string, days: number): string {
  const date = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}
