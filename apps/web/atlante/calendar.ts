/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The days of the calendars (compito 03, pezzo 3: Il tuo lavoro and the project; gen10.py and gen11.py): the
 * weeks of a month from Monday, the days of a week, the range to ask the server, the title in Italian and the
 * blocks a day of the month shows.
 */

export type TCalendarLayout = "mese" | "settimana";

const MONTH_NAMES = new Intl.DateTimeFormat("it-IT", { month: "long" });
const DAY_NAMES = new Intl.DateTimeFormat("it-IT", { weekday: "short" });
const LONG_DAY_NAMES = new Intl.DateTimeFormat("it-IT", { weekday: "long" });

/** In the month, at most three rows a day: with more, two and "+ N altre" (gen10.py, blocchi). */
export const MONTH_ROWS = 3;

export function toDay(day: string): Date {
  const [year, month, date] = day.split("-").map(Number);
  return new Date(year, month - 1, date);
}

export function isoDay(day: Date): string {
  const month = `${day.getMonth() + 1}`.padStart(2, "0");
  const date = `${day.getDate()}`.padStart(2, "0");
  return `${day.getFullYear()}-${month}-${date}`;
}

export function addDays(day: Date, count: number): Date {
  return new Date(day.getFullYear(), day.getMonth(), day.getDate() + count);
}

export function mondayOf(day: Date): Date {
  return addDays(day, -((day.getDay() + 6) % 7));
}

/** The Monday of "questa settimana": this week's, the next one on Saturday and Sunday. One rule for the Home, Il tuo
 * lavoro and the Sfera (as week_days of the server, my_work.py). */
export function shownMonday(day: Date): Date {
  return addDays(mondayOf(day), day.getDay() === 0 || day.getDay() === 6 ? 7 : 0);
}

export function isWeekend(day: Date): boolean {
  return day.getDay() === 0 || day.getDay() === 6;
}

/** The day a calendar opens on ("Oggi"): today, or on Saturday and Sunday the Monday after, as "questa settimana".
 * With Saturday and Sunday shown in the calendar, today itself (Rick, 22 November): who switches them on works at
 * the weekend and wants today in the circle. */
export function shownToday(day: Date, weekends = false): Date {
  return isWeekend(day) && !weekends ? shownMonday(day) : day;
}

function capitalized(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function monthName(day: Date): string {
  return MONTH_NAMES.format(day);
}

/** "lun", "mar"... */
export function shortDayName(day: Date): string {
  return DAY_NAMES.format(day).replace(".", "");
}

/** "Martedì 27 ottobre", the day chosen on the phone. */
export function longDay(day: Date): string {
  return capitalized(`${LONG_DAY_NAMES.format(day)} ${day.getDate()} ${monthName(day)}`);
}

/** The days the calendar shows, week by week: the whole weeks of the month, or the week of the day. Without
 * Saturday and Sunday unless the person switched them on. */
export function calendarWeeks(layout: TCalendarLayout, anchor: Date, weekends: boolean): Date[][] {
  const first = layout === "mese" ? mondayOf(new Date(anchor.getFullYear(), anchor.getMonth(), 1)) : mondayOf(anchor);
  const last =
    layout === "mese" ? mondayOf(new Date(anchor.getFullYear(), anchor.getMonth() + 1, 0)) : mondayOf(anchor);
  const weeks: Date[][] = [];
  for (let monday = first; monday <= last; monday = addDays(monday, 7)) {
    const days = Array.from({ length: 7 }, (_, offset) => addDays(monday, offset));
    weeks.push(weekends ? days : days.filter((day) => !isWeekend(day)));
  }
  return weeks;
}

/** First and last day to ask the server, Saturday and Sunday included. */
export function calendarRange(layout: TCalendarLayout, anchor: Date): [string, string] {
  const weeks = calendarWeeks(layout, anchor, true);
  return [isoDay(weeks[0][0]), isoDay(weeks[weeks.length - 1][6])];
}

/** "Ottobre 2026"; the week: "26 - 30 ottobre 2026", "28 settembre - 2 ottobre 2026". */
export function calendarTitle(layout: TCalendarLayout, anchor: Date, weekends: boolean): string {
  if (layout === "mese") return capitalized(`${monthName(anchor)} ${anchor.getFullYear()}`);
  const monday = mondayOf(anchor);
  const end = addDays(monday, weekends ? 6 : 4);
  const year = end.getFullYear();
  if (monday.getMonth() === end.getMonth()) return `${monday.getDate()} - ${end.getDate()} ${monthName(end)} ${year}`;
  const start = `${monday.getDate()} ${monthName(monday)}${monday.getFullYear() === year ? "" : ` ${monday.getFullYear()}`}`;
  return `${start} - ${end.getDate()} ${monthName(end)} ${year}`;
}

/** The month or the week before (-1) or after (+1). */
export function shiftAnchor(layout: TCalendarLayout, anchor: Date, step: number): Date {
  if (layout === "settimana") return addDays(mondayOf(anchor), 7 * step);
  return new Date(anchor.getFullYear(), anchor.getMonth() + step, 1);
}

/** The number in the corner of a day: "1 ott" on the first of the month. */
export function dayNumber(day: Date): string {
  return day.getDate() === 1 ? `1 ${monthName(day).slice(0, 3)}` : `${day.getDate()}`;
}

/** The blocks a day of the month shows and how many stay behind "+ N altre". */
export function monthBlocks<T>(items: T[], rows = MONTH_ROWS): { shown: T[]; more: number } {
  if (items.length <= rows) return { shown: items, more: 0 };
  return { shown: items.slice(0, rows - 1), more: items.length - (rows - 1) };
}

/** The entries by day, in the order the server gives (inside a day: late, to do by urgency, on the way, done). */
export function byDay<T extends { day: string }>(entries: T[]): Map<string, T[]> {
  const days = new Map<string, T[]>();
  for (const entry of entries) {
    const list = days.get(entry.day);
    if (list) list.push(entry);
    else days.set(entry.day, [entry]);
  }
  return days;
}
