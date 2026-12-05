/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The page Notifiche (compito 03, pezzo 5; docs/proposta-notifiche.md, "Come si vedono"): groups by day and one row
 * per task and per day, with "e altri N".
 */

import { sortBy } from "lodash-es";
import { addDays, isoDay, mondayOf, toDay } from "@/atlante/calendar";

export type TNoticeKind =
  | "tocca_a_te"
  | "correzioni"
  | "menzione"
  | "da_guardare"
  | "nessuna_correzione"
  | "consegna_spostata"
  | "in_ritardo"
  | "commento"
  | "da_assegnare"
  | "cliente"
  | "promemoria"
  | "chiusa";

export type TNotice = {
  id: string;
  kind: TNoticeKind;
  /** The field of the notice: "atlante_client_changes" shows the icon Clienti. */
  field: string | null;
  /** The sentence in pieces: [text, "b" for the title of the task in bold]. */
  text: [string, "b" | null][];
  actor: { id: string; name: string; avatar_url: string | null } | null;
  client_id: string | null;
  project: { id: string; name: string; identifier: string } | null;
  issue: { id: string | null; name: string | null; sequence_id: number | null };
  created_at: string;
  day: string;
  when: string;
  read: boolean;
  archived: boolean;
  snoozed_till: string | null;
  until: string | null;
  open: { section?: "revisioni" | "commenti" | "dettagli" | "consegna"; comment_id?: string | null };
};

export type TNotices = {
  today: string;
  counts: { tutte: number; menzioni: number };
  clients: string[];
  kinds: TNoticeKind[];
  rows: TNotice[];
};

export type TNoticeTab = "tutte" | "menzioni";
export type TNoticeState = "" | "non_lette" | "rimandate" | "archiviate";
export type TNoticeGroup = "oggi" | "ieri" | "settimana" | "prima";

/** One row of the list: the latest notice of a task in a day, and the others of that day under it. */
export type TNoticeRow = { key: string; latest: TNotice; others: TNotice[] };

export function groupOf(day: string, today: string): TNoticeGroup {
  if (day === today) return "oggi";
  if (day === isoDay(addDays(toDay(today), -1))) return "ieri";
  if (day >= isoDay(mondayOf(toDay(today)))) return "settimana";
  return "prima";
}

/** The rows by day group (Oggi, Ieri, Questa settimana, Prima), the latest first; a task with several notices in
 * the same day is one row. The notices come newest first. */
export function noticeGroups(notices: TNotice[], today: string): { group: TNoticeGroup; rows: TNoticeRow[] }[] {
  const order: TNoticeGroup[] = ["oggi", "ieri", "settimana", "prima"];
  const rows = new Map<string, TNoticeRow>();
  for (const notice of notices) {
    const key = `${notice.issue.id ?? notice.id}:${notice.day}`;
    const row = rows.get(key);
    if (row) row.others.push(notice);
    else rows.set(key, { key, latest: notice, others: [] });
  }
  return order
    .map((group) => ({ group, rows: [...rows.values()].filter((row) => groupOf(row.latest.day, today) === group) }))
    .filter((block) => block.rows.length > 0);
}

/** How a notice is counted in "e altri N": its type, or "consegna_dopo" for the delivery after the Pubblicazione,
 * which is not a delivery moved (Rick's test of the pezzo 5, BTMS-4). */
export type TNoticeCounted = TNoticeKind | "consegna_dopo";

export function countedAs(notice: TNotice): TNoticeCounted {
  return notice.field === "atlante_after_publication" ? "consegna_dopo" : notice.kind;
}

/** What is inside "e altri N": how many of each type, the most first ("3 commenti, consegna spostata"). */
export function othersByKind(others: TNotice[]): { kind: TNoticeCounted; count: number }[] {
  const counts = new Map<TNoticeCounted, number>();
  for (const other of others) counts.set(countedAs(other), (counts.get(countedAs(other)) ?? 0) + 1);
  return sortBy(
    [...counts].map(([kind, count]) => ({ kind, count })),
    (entry) => -entry.count
  );
}

/** The notices of a row not read yet: opening the row, or "Segna come letta", reads all of them. */
export function unreadOf(row: TNoticeRow): string[] {
  return [row.latest, ...row.others].filter((notice) => !notice.read).map((notice) => notice.id);
}

/** Put off: "1 giorno", "3 giorni" at the same hour; "lunedì" (the next one) at 9 in the morning, so the notice is
 * there when the week starts (Rick, 22 November). */
export function snoozeDate(choice: "1" | "3" | "lunedi", now: Date = new Date()): Date {
  const days = choice === "1" ? 1 : choice === "3" ? 3 : (8 - now.getDay()) % 7 || 7;
  const when = new Date(now);
  when.setDate(when.getDate() + days);
  if (choice === "lunedi") when.setHours(9, 0, 0, 0);
  return when;
}
