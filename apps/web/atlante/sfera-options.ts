/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The choices of the Sfera di cristallo (compito 03, pezzo 4; regole_sfera.py): the view, the rows of the Board, the
 * groups of the List, the quick filters (the same in every view) and the rows closed. Remembered for each person, on
 * this device.
 */

import { action, makeObservable, observable } from "mobx";
import { ALL_WORK, settingsOf } from "@/atlante/sfera-views";
import type { TAtlanteSferaViewSettings } from "@/atlante/types";

export type TSferaView = "bacheca" | "elenco" | "calendario" | "tabella";
/** The columns of the Board: the moments, the same for everybody, or the real phases, with one kind of work
 * (compito 03, pezzo 9). */
export type TSferaColumns = "momenti" | "fasi";
export type TSferaRows = "cliente" | "persona" | "tipo" | "progetto" | "nessuna";
export type TSferaGroups = "cliente" | "persona" | "tipo" | "progetto" | "momento";
export type TSferaDelivery = "tutte" | "ritardo" | "oggi" | "settimana" | "prossima";
export type TSferaSort = "consegna" | "pubblicazione" | "task" | "cliente" | "fase" | "momento" | "persona" | "urgenza";

type TSaved = {
  view: TSferaView;
  rows: TSferaRows;
  groups: TSferaGroups;
  person: string | null;
  clients: string[];
  workType: string | null;
  delivery: TSferaDelivery;
  onlyFollowed: boolean | null;
  closed: string[];
  showDoneColumn: boolean;
  showDoneRows: boolean;
  columns: TSferaColumns;
  closedPhases: string[];
  viewId: string | null;
  ownWork: TOwnWork | null;
};

/** "Tutto il lavoro" as the person left it: its choices and Plane's "Filtri". */
type TOwnWork = { settings: TAtlanteSferaViewSettings; filters: Record<string, unknown> };

class SferaOptions {
  person = "";
  view: TSferaView = "bacheca";
  rows: TSferaRows = "cliente";
  groups: TSferaGroups = "cliente";
  executor: string | null = null;
  clients: string[] = [];
  workType: string | null = null;
  delivery: TSferaDelivery = "tutte";
  /** "Solo i clienti che segui": null until the person chooses, then the first choice depends on the role. */
  onlyFollowed: boolean | null = null;
  /** The rows (of the Board) and groups (of the List) the person closed. */
  closed: string[] = [];
  /** Visualizza: the column Fatto of the Board (on at the start), the tasks closed this month in the List and the
   * Table (off at the start: they show the work going on). */
  showDoneColumn = true;
  showDoneRows = false;
  /** The Board by phase (pezzo 9): "Colonne: Momenti | Fasi", and the phases the person closed by hand into the bar
   * on the left. */
  columns: TSferaColumns = "momenti";
  closedPhases: string[] = [];
  /** The saved view the person is looking at; null for "Tutto il lavoro". */
  viewId: string | null = null;
  /** "Tutto il lavoro" as the person left it, kept while they look at a saved view: it comes back as it was. */
  ownWork: TOwnWork | null = null;
  /** Plane's "Filtri" of "Tutto il lavoro" to put back when the Sfera opens, after the Home left a saved view
   * (#104); only for this visit. */
  filtersToPut: Record<string, unknown> | null = null;
  /** Only for this visit: the column Fatto opened, the order of the Table. */
  doneOpen = false;
  sort: TSferaSort = "consegna";
  sortDown = false;

  /** Without a name the choices are a draft (the window "Nuova vista"): nothing is remembered on the device. */
  constructor(private readonly name: string | null) {
    makeObservable(this, {
      person: observable,
      view: observable,
      rows: observable,
      groups: observable,
      executor: observable,
      clients: observable,
      workType: observable,
      delivery: observable,
      onlyFollowed: observable,
      closed: observable,
      showDoneColumn: observable,
      showDoneRows: observable,
      columns: observable,
      closedPhases: observable,
      viewId: observable,
      ownWork: observable.ref,
      doneOpen: observable,
      sort: observable,
      sortDown: observable,
      load: action,
      sortBy: action,
      set: action,
      toggleClient: action,
      toggleClosed: action,
      togglePhase: action,
      applyView: action,
      openView: action,
      backToAllWork: action,
      openAllWork: action,
      takeFiltersToPut: action,
      setDoneOpen: action,
    });
  }

  private get key() {
    return `atlante-${this.name}-${this.person}`;
  }

  load(person: string) {
    if (this.person === person) return;
    this.person = person;
    let saved: Partial<TSaved> = {};
    try {
      saved = JSON.parse(window.localStorage.getItem(this.key) ?? "{}") as Partial<TSaved>;
    } catch {
      saved = {};
    }
    this.view = saved.view ?? "bacheca";
    this.rows = saved.rows ?? (this.name === "sfera" ? "cliente" : "nessuna");
    this.groups = saved.groups ?? "cliente";
    this.executor = saved.person ?? null;
    this.clients = saved.clients ?? [];
    this.workType = saved.workType ?? null;
    this.delivery = saved.delivery ?? "tutte";
    this.onlyFollowed = saved.onlyFollowed ?? null;
    this.closed = saved.closed ?? [];
    this.showDoneColumn = saved.showDoneColumn ?? true;
    this.showDoneRows = saved.showDoneRows ?? false;
    this.columns = saved.columns ?? "momenti";
    this.closedPhases = saved.closedPhases ?? [];
    this.viewId = saved.viewId ?? null;
    this.ownWork = saved.ownWork ?? null;
  }

  private save() {
    if (!this.name) return;
    try {
      const saved: TSaved = {
        view: this.view,
        rows: this.rows,
        groups: this.groups,
        person: this.executor,
        clients: this.clients,
        workType: this.workType,
        delivery: this.delivery,
        onlyFollowed: this.onlyFollowed,
        closed: this.closed,
        showDoneColumn: this.showDoneColumn,
        showDoneRows: this.showDoneRows,
        columns: this.columns,
        closedPhases: this.closedPhases,
        viewId: this.viewId,
        ownWork: this.ownWork,
      };
      window.localStorage.setItem(this.key, JSON.stringify(saved));
    } catch {
      // only for this visit
    }
  }

  set<
    K extends
      | "view"
      | "rows"
      | "groups"
      | "executor"
      | "workType"
      | "delivery"
      | "onlyFollowed"
      | "clients"
      | "showDoneColumn"
      | "showDoneRows"
      | "columns"
      | "closedPhases",
  >(key: K, value: SferaOptions[K]) {
    (this as SferaOptions)[key] = value;
    this.save();
  }

  toggleClient(id: string) {
    this.clients = this.clients.includes(id) ? this.clients.filter((one) => one !== id) : [...this.clients, id];
    this.save();
  }

  toggleClosed(key: string) {
    this.closed = this.closed.includes(key) ? this.closed.filter((one) => one !== key) : [...this.closed, key];
    this.save();
  }

  /** A phase closed by hand into the bar of the Board by phase, or opened again as a column. */
  togglePhase(key: string) {
    this.closedPhases = this.closedPhases.includes(key)
      ? this.closedPhases.filter((one) => one !== key)
      : [...this.closedPhases, key];
    this.save();
  }

  /** A saved view is opened (or "Tutto il lavoro", with null and the Sfera as it starts): its choices take the
   * place of the ones on the screen. What is of the person only (the rows closed, "Mostra le fatte") stays. */
  applyView(viewId: string | null, settings: TAtlanteSferaViewSettings) {
    this.viewId = viewId;
    this.view = settings.layout;
    this.columns = settings.columns;
    this.rows = settings.rows;
    this.groups = settings.groups;
    this.executor = settings.executor;
    this.clients = [...settings.clients];
    this.workType = settings.workType;
    this.delivery = settings.delivery;
    this.onlyFollowed = settings.onlyFollowed;
    this.closedPhases = [...settings.closedPhases];
    this.save();
  }

  /** A saved view is chosen in the menu. Coming from "Tutto il lavoro", what the person had there (with Plane's
   * "Filtri" `filters`) is kept aside. */
  openView(viewId: string, settings: TAtlanteSferaViewSettings, filters: Record<string, unknown>) {
    if (this.viewId === null) this.ownWork = { settings: settingsOf(this), filters };
    this.applyView(viewId, settings);
  }

  /** Back to "Tutto il lavoro", as the person left it (the Sfera as it starts, the first time). Returns Plane's
   * "Filtri" to put back. */
  backToAllWork(): Record<string, unknown> {
    const own = this.ownWork ?? { settings: ALL_WORK, filters: {} };
    this.ownWork = null;
    this.applyView(null, own.settings);
    return own.filters;
  }

  /** From the Home ("Calendario delle uscite", "Tutto il team"; #104, Rick, 26 November): always "Tutto il lavoro",
   * the view that is not saved, shown as `view` (with `rows` for the team): a saved view is never changed by a link
   * of the Home. To go back to it one chooses it in the menu. */
  openAllWork(view: TSferaView, rows?: TSferaRows) {
    if (this.viewId !== null) this.filtersToPut = this.backToAllWork();
    this.view = view;
    if (rows) this.rows = rows;
    this.save();
  }

  /** The "Filtri" the Home left to put back, once. */
  takeFiltersToPut(): Record<string, unknown> | null {
    const filters = this.filtersToPut;
    this.filtersToPut = null;
    return filters;
  }

  setDoneOpen(value: boolean) {
    this.doneOpen = value;
  }

  /** A click on the same header turns the order around. */
  sortBy(column: TSferaSort) {
    this.sortDown = this.sort === column ? !this.sortDown : false;
    this.sort = column;
  }
}

/** The Sfera: the Board with rows by client at the start. */
export const sferaOptions = new SferaOptions("sfera");
/** The Board of Il tuo lavoro: no rows at the start; its filters are Clienti and Tipo di lavoro. */
export const yourWorkBoardOptions = new SferaOptions("il-tuo-lavoro-bacheca");

export type TSferaOptions = SferaOptions;

/** The choices of a view while it is made or changed in its window: a draft, not the Sfera on the screen. */
export function draftSferaOptions(settings: TAtlanteSferaViewSettings): TSferaOptions {
  const draft = new SferaOptions(null);
  draft.applyView(null, settings);
  return draft;
}
