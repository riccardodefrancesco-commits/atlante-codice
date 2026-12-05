/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The Home by role (screen 2, compito 03, pezzo 2; regole_home.py in zeta3-progetti): how the list "Da fare"
 * groups its rows and what a chosen day keeps. The server decides which rows enter and in which day group.
 */

import { orderBy } from "lodash-es";
import type { TAtlanteHomeBucket, TAtlanteWorkRow } from "@/atlante/types";

export type THomeGrouping = "giorno" | "cliente" | "tipo" | "persona";
export type THomeWhose = "mine" | "team";

export type THomeGroup = {
  key: string;
  label: string;
  rows: TAtlanteWorkRow[];
  /** All the rows of the group, also the ones the server did not send (the Home shows the first ones). */
  count: number;
  red?: boolean;
  /** "Per persona": the executor of the group. */
  personId?: string;
  /** "Per cliente": the color of the client. */
  color?: string | null;
};

export const BUCKET_ORDER: TAtlanteHomeBucket[] = ["ritardo", "oggi", "domani", "settimana"];
const PRIORITY_ORDER: Record<string, number> = { urgent: 0, high: 1, medium: 2, low: 3, none: 4 };

const urgencyOf = (row: TAtlanteWorkRow) => PRIORITY_ORDER[row.priority] ?? 9;
const dueOf = (row: TAtlanteWorkRow) => row.due ?? "9999";
const titleOf = (row: TAtlanteWorkRow) => row.title.toLocaleLowerCase("it");

/** Inside every group: urgency (Urgente, Prioritario, Standard, In blocco), then delivery, then title. */
export function byUrgency(rows: TAtlanteWorkRow[]): TAtlanteWorkRow[] {
  return orderBy(rows, [urgencyOf, dueOf, titleOf]);
}

function byDelivery(rows: TAtlanteWorkRow[]): TAtlanteWorkRow[] {
  return orderBy(rows, [dueOf, urgencyOf, titleOf]);
}

/** "Per giorno": In ritardo, Oggi, Domani, Entro venerdì, only the ones with rows. */
export function groupByDay(
  rows: TAtlanteWorkRow[],
  labels: Record<string, string>,
  counts: Partial<Record<TAtlanteHomeBucket, number>> = {}
): THomeGroup[] {
  return BUCKET_ORDER.map((bucket) => {
    const inside = byUrgency(rows.filter((row) => row.bucket === bucket));
    return {
      key: bucket,
      label: labels[bucket] ?? bucket,
      rows: inside,
      count: Math.max(counts[bucket] ?? 0, inside.length),
      red: bucket === "ritardo",
    };
  }).filter((group) => group.rows.length > 0);
}

function groupBy(
  rows: TAtlanteWorkRow[],
  keyOf: (row: TAtlanteWorkRow) => string,
  labelOf: (row: TAtlanteWorkRow) => string,
  extra: (row: TAtlanteWorkRow) => Partial<THomeGroup> = () => ({})
): THomeGroup[] {
  const groups = new Map<string, THomeGroup>();
  for (const row of rows) {
    const key = keyOf(row);
    const group = groups.get(key) ?? { key, label: labelOf(row), rows: [], count: 0, ...extra(row) };
    group.rows.push(row);
    group.count += 1;
    groups.set(key, group);
  }
  return orderBy([...groups.values()], [(group) => group.label.toLocaleLowerCase("it")]);
}

/** "Per cliente": a group for each client, in alphabetical order, inside by delivery. */
export function groupByClient(rows: TAtlanteWorkRow[], withoutClient: string): THomeGroup[] {
  const groups = groupBy(
    rows,
    (row) => row.client?.code ?? "",
    (row) => row.client?.name ?? row.client?.code ?? withoutClient,
    (row) => ({ color: row.client?.color ?? null })
  );
  // The groups are new objects: their rows can be put in order in place.
  for (const group of groups) group.rows = byDelivery(group.rows);
  return groups;
}

/** "Per tipo di lavoro": a group for each kind of work of the tasks, in alphabetical order. */
export function groupByType(rows: TAtlanteWorkRow[], withoutType: string): THomeGroup[] {
  const groups = groupBy(
    rows,
    (row) => row.work_type ?? "",
    (row) => row.work_type_name || withoutType
  );
  // The groups are new objects: their rows can be put in order in place.
  for (const group of groups) group.rows = byUrgency(group.rows);
  return groups;
}

/** "Per persona": first "In ritardo" with every late task, then a group for each executor, who has more first.
 * Who coordinates sees, for each person, only the deliveries of today. */
export function groupByPerson(
  rows: TAtlanteWorkRow[],
  nameOf: (id: string) => string,
  labels: Record<string, string>,
  onlyToday: boolean
): THomeGroup[] {
  const late = byUrgency(rows.filter((row) => row.bucket === "ritardo"));
  const others = rows.filter((row) => row.bucket !== "ritardo" && (!onlyToday || row.bucket === "oggi"));
  const people = new Map<string, TAtlanteWorkRow[]>();
  for (const row of others)
    for (const id of row.executor_ids.length ? row.executor_ids : [""])
      people.set(id, [...(people.get(id) ?? []), row]);
  const groups: THomeGroup[] = orderBy(
    [...people.entries()].map(([id, inside]) => ({
      key: `persona-${id}`,
      label: nameOf(id),
      rows: byUrgency(inside),
      count: inside.length,
      personId: id,
    })),
    [(group) => -group.count, (group) => group.label.toLocaleLowerCase("it")]
  );
  return late.length
    ? [{ key: "ritardo", label: labels.ritardo ?? "", rows: late, count: late.length, red: true }, ...groups]
    : groups;
}

/** A day chosen in the week: its deliveries (on a day gone, what is still late from it). */
export function onDay(rows: TAtlanteWorkRow[], day: string | null): TAtlanteWorkRow[] {
  return day ? rows.filter((row) => row.due === day) : rows;
}

/** "Fatte oggi": the time a task was passed on, "10:05". */
export function doneTime(doneAt: string | undefined): string {
  if (!doneAt) return "";
  return new Intl.DateTimeFormat("it-IT", { hour: "2-digit", minute: "2-digit", hour12: false }).format(
    new Date(doneAt)
  );
}

/** "Cliente · Progetto". */
export function clientAndProject(row: TAtlanteWorkRow): string {
  return row.client?.name ? `${row.client.name} · ${row.project_name}` : row.project_name;
}

/** Where the Account of a project is chosen: its settings, page Fasi, at the roles (the yellow notice "Manca
 * l'Account" is there). The link "Scegli l'Account" of the Home goes here. */
export const ACCOUNT_SETTINGS_ANCHOR = "atlante-ruoli";
export const accountSettingsPath = (workspaceSlug: string, projectId: string) =>
  `/${workspaceSlug}/settings/projects/${projectId}/states/#${ACCOUNT_SETTINGS_ANCHOR}`;
