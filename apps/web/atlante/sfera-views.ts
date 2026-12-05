/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The rules of the saved views of the Sfera and of the Board by phase (compito 03, pezzo 9;
 * docs/proposta-bacheca-di-reparto.md of zeta3-progetti): what a view remembers, when the screen is no longer the
 * saved view ("Hai cambiato <vista>"), when the columns can be the real phases, where a card can be left and what a
 * task made from a view takes.
 */

import { isEqual, sortBy } from "lodash-es";
import type {
  TAtlanteBoardIssue,
  TAtlantePhaseColumn,
  TAtlantePhaseStates,
  TAtlanteSferaView,
  TAtlanteSferaViewSettings,
} from "@/atlante/types";

/** The Sfera as it starts: "Tutto il lavoro", the view that is always there and that nobody takes away. */
export const ALL_WORK: TAtlanteSferaViewSettings = {
  layout: "bacheca",
  columns: "momenti",
  rows: "cliente",
  groups: "cliente",
  executor: null,
  clients: [],
  workType: null,
  delivery: "tutte",
  onlyFollowed: null,
  closedPhases: [],
};

/** What of the screen a view remembers. */
export type TViewSource = {
  view: TAtlanteSferaViewSettings["layout"];
  columns: TAtlanteSferaViewSettings["columns"];
  rows: TAtlanteSferaViewSettings["rows"];
  groups: TAtlanteSferaViewSettings["groups"];
  executor: string | null;
  clients: string[];
  workType: string | null;
  delivery: TAtlanteSferaViewSettings["delivery"];
  onlyFollowed: boolean | null;
  closedPhases: string[];
};

/** The columns can be the real phases only with one kind of work: then every task has the same phases. */
export const canShowPhases = (workType: string | null | undefined): workType is string => !!workType;

/** The columns on the screen: the phases only when they can be shown, otherwise the moments. */
export const shownColumns = (
  columns: TAtlanteSferaViewSettings["columns"],
  workType: string | null | undefined
): TAtlanteSferaViewSettings["columns"] => (columns === "fasi" && canShowPhases(workType) ? "fasi" : "momenti");

/** The choices on the screen, as a view saves them. */
export function settingsOf(source: TViewSource): TAtlanteSferaViewSettings {
  return {
    layout: source.view,
    columns: shownColumns(source.columns, source.workType),
    rows: source.rows,
    groups: source.groups,
    executor: source.executor,
    clients: [...source.clients],
    workType: source.workType,
    delivery: source.delivery,
    onlyFollowed: source.onlyFollowed,
    closedPhases: [...source.closedPhases],
  };
}

/** Lists compared without their order: the clients, the closed phases. */
const sorted = (settings: TAtlanteSferaViewSettings): TAtlanteSferaViewSettings => ({
  ...settings,
  clients: sortBy(settings.clients),
  closedPhases: sortBy(settings.closedPhases),
});

/** Plane's "Filtri" without the empty ones: no filter is the same as an empty one. */
const withFilters = (filters: Record<string, unknown> | null | undefined) =>
  filters && Object.keys(filters).length ? filters : {};

/** True when the screen is no longer the saved view: a filter, the columns, the rows or a closed phase changed.
 * The view chosen with the buttons at the top (Bacheca, Elenco, Calendario, Tabella) does not count: "Come la
 * mostra" is only how the view opens. */
export function viewChanged(
  saved: Pick<TAtlanteSferaView, "settings" | "filters">,
  now: TAtlanteSferaViewSettings,
  filters: Record<string, unknown> | null | undefined
): boolean {
  const same = (settings: TAtlanteSferaViewSettings) => ({ ...sorted(settings), layout: "bacheca" });
  return !isEqual(same(saved.settings), same(now)) || !isEqual(withFilters(saved.filters), withFilters(filters));
}

/** "Duplica" of a view: a new view with the same choices and a free name, of who duplicates it, starting from "Solo
 * io" as every new view (Rick, 23 November): a copy of a shared view is shared only when one chooses it. */
export function copyOfView(
  view: Pick<TAtlanteSferaView, "name" | "settings" | "filters">,
  taken: string[]
): {
  mode: "screen";
  name: string;
  access: TAtlanteSferaView["access"];
  settings: TAtlanteSferaViewSettings;
  filters: Record<string, unknown>;
} {
  return {
    mode: "screen",
    name: copyName(view.name, taken),
    access: "io",
    settings: view.settings,
    filters: view.filters,
  };
}

/** The name proposed for a copy: "Produzione video (copia)", "Produzione video (copia 2)"... never one already
 * taken. */
export function copyName(name: string, taken: string[]): string {
  const used = new Set(taken.map((one) => one.trim().toLowerCase()));
  const base = name.replace(/ \(copia(?: \d+)?\)$/, "");
  for (let number = 1; ; number += 1) {
    const candidate = number === 1 ? `${base} (copia)` : `${base} (copia ${number})`;
    if (!used.has(candidate.toLowerCase())) return candidate;
  }
}

/** The name is free: not empty, not "Tutto il lavoro", not the one of another view the person sees. */
export function nameProblem(
  name: string,
  views: Pick<TAtlanteSferaView, "id" | "name">[],
  allWork: string,
  editingId?: string
): "empty" | "taken" | "long" | null {
  const clean = name.trim().replace(/\s+/g, " ");
  if (!clean) return "empty";
  if (clean.length > 80) return "long";
  const lower = clean.toLowerCase();
  if (lower === allWork.toLowerCase()) return "taken";
  return views.some((view) => view.id !== editingId && view.name.trim().toLowerCase() === lower) ? "taken" : null;
}

/** What a task made from the screen takes (the row written in the window): the kind of work, when the view has one,
 * and the client, when it has only one. */
export function newTaskFacts(settings: Pick<TAtlanteSferaViewSettings, "workType" | "clients">): {
  workType: string | null;
  clientId: string | null;
} {
  return { workType: settings.workType, clientId: settings.clients.length === 1 ? settings.clients[0] : null };
}

/** The Board by phase: the columns of a kind of work, the ones closed into the bar and the open ones. A phase is in
 * the bar when the person closed it by hand (or the view saved it closed); the bar itself adds the empty ones. */
export function phaseColumns(
  phases: Record<string, TAtlantePhaseColumn[]> | undefined,
  workType: string | null | undefined
): TAtlantePhaseColumn[] {
  return (workType && phases?.[workType]) || [];
}

/** The tasks of a column. */
export const inPhase = <T extends Pick<TAtlanteBoardIssue, "atlante_phase">>(issues: T[], key: string): T[] =>
  issues.filter((issue) => issue.atlante_phase === key);

/** The state a card takes when it is left on a column: the state of that phase in its own project. Undefined when
 * its project does not have that phase (a phase made by hand in another project): the card cannot be left there. */
export function targetState(
  states: TAtlantePhaseStates | undefined,
  issue: Pick<TAtlanteBoardIssue, "project_id">,
  key: string
): string | undefined {
  return issue.project_id ? states?.[issue.project_id]?.[key] : undefined;
}

/** Where a card can be left: on another phase of its own row (who does the work is decided by the phase and the
 * roles, and the editor is chosen in the sheet: from a row to another it is not dragged), and only on a phase its
 * project has. */
export function canLeaveOn(
  states: TAtlantePhaseStates | undefined,
  issue: Pick<TAtlanteBoardIssue, "project_id" | "atlante_phase">,
  from: { row: string },
  to: { row: string; phase: string }
): boolean {
  if (from.row !== to.row || issue.atlante_phase === to.phase) return false;
  return !!targetState(states, issue, to.phase);
}

/** How many of Plane's "Filtri" a view carries: the conditions at the top of its expression. */
export function filterCount(filters: Record<string, unknown> | null | undefined): number {
  if (!filters) return 0;
  const keys = Object.keys(filters);
  if (!keys.length) return 0;
  const group = filters.and ?? filters.or;
  return Array.isArray(group) ? group.length : keys.length;
}

/** Plane's window "Nuova task": the project it opens with. From a view of the Sfera the project is obligatory and
 * chosen by the person: with more than one, none is chosen for them. Outside a view it is Plane's own choice: the
 * project of the page, otherwise the first. */
export function firstProjectOfViewTask(
  view: { mustChoose: boolean } | null,
  allowed: string[],
  fromPage?: string
): string {
  if (!view) return fromPage ?? allowed[0];
  return view.mustChoose ? "" : allowed[0];
}
