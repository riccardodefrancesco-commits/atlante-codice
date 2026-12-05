/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The list of projects (screen 4 of release 0.5, compito 03, pezzo 6; regole_progetti.py and
 * docs/proposta-elenco-progetti.md of zeta3-progetti, approved by Rick on 28 October 2026): the choices of the page,
 * remembered for each person on this device, and the rules that filter, order and group the projects. The numbers
 * of every project come from the server (apps/api/plane/atlante/projects_list.py).
 */

import { orderBy } from "lodash-es";
import { action, makeObservable, observable } from "mobx";

/** What the server says of a project. */
export type TAtlanteProjectRow = {
  id: string;
  /** The person is in the project (the admin sees also the others). */
  member: boolean;
  /** With the versions of its logo and symbol: also a guest, who does not see the clients, gets them. */
  client: {
    id: string;
    code: string;
    name: string;
    color: string;
    images?: { logo?: string; simbolo?: string };
  } | null;
  template: string | null;
  /** "Social", "Video", "Brand"... */
  kind: string | null;
  continuous: boolean;
  account: string | null;
  people: string[];
  /** A guest who sees only their own tasks: no numbers of the others, null and not zero (riprova del pezzo 6). */
  limited: boolean;
  open: number | null;
  late: number | null;
  release: string | null;
  /** "oggi", "gio 29", "gio 12 nov". */
  release_text: string | null;
  done: number | null;
  total: number | null;
  month: string | null;
  /** "9 di 14 fatte a ottobre", "18 di 30 fatte". */
  progress_text: string;
  /** "9 di 14 a ottobre", "18 di 30". */
  progress_short: string;
  /** The image of the project was chosen by somebody: otherwise the logo, or the code, of the client. */
  chosen_image: boolean;
};

/** What the page needs of Plane's project. */
export type TProjectBasics = { id: string; name: string; archived_at: string | null };

export type TProjectsView = "schede" | "elenco";
export type TProjectsGroup = "nessuno" | "cliente" | "tipo";
export type TProjectsSort =
  | "cliente"
  | "nome"
  | "tipo"
  | "account"
  | "aperte"
  | "ritardo"
  | "uscita"
  | "avanzamento"
  | "persone";

export const CARD_SORTS: TProjectsSort[] = ["cliente", "nome", "ritardo", "uscita", "avanzamento"];
export const GROUPS: TProjectsGroup[] = ["cliente", "tipo", "nessuno"];
/** The numbers start from the biggest: "In ritardo" shows first the project with more late tasks. */
const FROM_THE_TOP = new Set<TProjectsSort>(["aperte", "ritardo", "avanzamento", "persone"]);

type TSaved = {
  view: TProjectsView;
  cardGroups: TProjectsGroup;
  listGroups: TProjectsGroup;
  sort: TProjectsSort;
  mine: boolean | null;
  clients: string[];
  kinds: string[];
  archived: boolean;
  account: string | null;
  person: string | null;
};

class ProjectsOptions {
  person = "";
  view: TProjectsView = "schede";
  /** Schede: no groups at the start, each client has few projects (Rick, 28 October); Elenco: by client. */
  cardGroups: TProjectsGroup = "nessuno";
  listGroups: TProjectsGroup = "cliente";
  sort: TProjectsSort = "cliente";
  sortDown = false;
  /** "I miei progetti": null until the person chooses; on at the start, off for the admin. */
  mine: boolean | null = null;
  clients: string[] = [];
  kinds: string[] = [];
  archived = false;
  account: string | null = null;
  worker: string | null = null;
  /** Only for this visit. */
  search = "";

  constructor() {
    makeObservable(this, {
      person: observable,
      view: observable,
      cardGroups: observable,
      listGroups: observable,
      sort: observable,
      sortDown: observable,
      mine: observable,
      clients: observable,
      kinds: observable,
      archived: observable,
      account: observable,
      worker: observable,
      search: observable,
      load: action,
      set: action,
      toggle: action,
      sortBy: action,
      setSearch: action,
      clear: action,
    });
  }

  private get key() {
    return `atlante-progetti-${this.person}`;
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
    this.view = saved.view === "elenco" ? "elenco" : "schede";
    this.cardGroups = saved.cardGroups ?? "nessuno";
    this.listGroups = saved.listGroups ?? "cliente";
    this.sort = saved.sort ?? "cliente";
    this.mine = saved.mine ?? null;
    this.clients = saved.clients ?? [];
    this.kinds = saved.kinds ?? [];
    this.archived = saved.archived ?? false;
    this.account = saved.account ?? null;
    this.worker = saved.person ?? null;
  }

  private save() {
    try {
      const saved: TSaved = {
        view: this.view,
        cardGroups: this.cardGroups,
        listGroups: this.listGroups,
        sort: this.sort,
        mine: this.mine,
        clients: this.clients,
        kinds: this.kinds,
        archived: this.archived,
        account: this.account,
        person: this.worker,
      };
      window.localStorage.setItem(this.key, JSON.stringify(saved));
    } catch {
      // only for this visit
    }
  }

  set<K extends "view" | "cardGroups" | "listGroups" | "sort" | "mine" | "archived" | "account" | "worker">(
    key: K,
    value: ProjectsOptions[K]
  ) {
    (this as ProjectsOptions)[key] = value;
    if (key === "sort") this.sortDown = false;
    this.save();
  }

  toggle(key: "clients" | "kinds", value: string) {
    const now = this[key];
    this[key] = now.includes(value) ? now.filter((one) => one !== value) : [...now, value];
    this.save();
  }

  clear(key: "clients" | "kinds") {
    this[key] = [];
    this.save();
  }

  /** A click on the title of a column orders by it; a second click turns the order around. */
  /** A click on the title of a column orders by it, a second click turns the order around, a third one goes back
   * to the order of the start, by client (prova del pezzo 6: the table is Atlante's, not Plane's). */
  sortBy(column: TProjectsSort) {
    if (this.sort === column && this.sortDown && column !== "cliente") {
      this.sort = "cliente";
      this.sortDown = false;
    } else {
      this.sortDown = this.sort === column ? !this.sortDown : false;
      this.sort = column;
    }
    this.save();
  }

  setSearch(value: string) {
    this.search = value;
  }
}

export const projectsOptions = new ProjectsOptions();
export type TProjectsOptions = ProjectsOptions;

/** "I miei progetti": on at the start, off for the admin (the only one who sees the projects of the others). */
export const mineIsOn = (options: Pick<TProjectsOptions, "mine">, isAdmin: boolean) => options.mine ?? !isAdmin;

export type TProjectItem = { project: TProjectBasics; row: TAtlanteProjectRow };

const plain = (text: string) =>
  text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();

/** The quick filters, the Filtri and the search: archived projects only with "Archiviati", the others without. */
export function filterProjects(items: TProjectItem[], options: TProjectsOptions, isAdmin: boolean) {
  const mine = mineIsOn(options, isAdmin);
  const search = plain(options.search.trim());
  return items.filter(({ project, row }) => {
    if (options.archived !== !!project.archived_at) return false;
    if (mine && !row.member) return false;
    if (options.clients.length && !(row.client && options.clients.includes(row.client.id))) return false;
    if (options.kinds.length && !(row.kind && options.kinds.includes(row.kind))) return false;
    if (options.account && row.account !== options.account) return false;
    if (options.worker && !row.people.includes(options.worker) && row.account !== options.worker) return false;
    if (search && !plain(`${project.name} ${row.client?.name ?? ""} ${row.client?.code ?? ""}`).includes(search))
      return false;
    return true;
  });
}

/** The ones without a client or a kind go at the end. */
const LAST = "\uFFFF";
const nameOf = (item: TProjectItem) => plain(item.project.name);
/** By client in alphabetical order, then by name; the projects without a client at the end. */
const clientOf = (item: TProjectItem) => (item.row.client ? plain(item.row.client.name) : LAST);
const ratio = (row: TAtlanteProjectRow) => (row.total ? (row.done ?? 0) / row.total : -1);

/** The order of the cards and of the rows of the list; the same order inside every group. A second click on the
 * same title (`down`) turns the whole order around. */
export function sortProjects(items: TProjectItem[], sort: TProjectsSort, down: boolean, names: (id: string) => string) {
  const value = (item: TProjectItem): number | string => {
    const { row } = item;
    switch (sort) {
      case "tipo":
        return row.kind ? plain(row.kind) : LAST;
      case "account":
        return row.account ? plain(names(row.account)) : LAST;
      // Without numbers (a guest who sees only their own tasks) at the end.
      case "aperte":
        return row.open ?? -1;
      case "ritardo":
        return row.late ?? -1;
      case "uscita":
        return row.release ?? "9999-12-31";
      case "avanzamento":
        return ratio(row);
      case "persone":
        return row.people.length;
      default:
        return "";
    }
  };
  const byValue = sort !== "cliente" && sort !== "nome";
  const keys = sort === "nome" ? [nameOf] : byValue ? [value, clientOf, nameOf] : [clientOf, nameOf];
  const ways = keys.map((_, index): "asc" | "desc" =>
    byValue && index === 0 && FROM_THE_TOP.has(sort) ? "desc" : "asc"
  );
  return orderBy(items, keys, down ? ways.map((way) => (way === "asc" ? "desc" : "asc")) : ways);
}

export type TProjectsGroupOf = {
  key: string;
  client: TAtlanteProjectRow["client"];
  kind: string | null;
  items: TProjectItem[];
};

/** The groups: by client in alphabetical order (the projects without a client at the end, "Senza cliente"), or by
 * kind of work; one group with everything when there are none. */
export function groupProjects(items: TProjectItem[], group: TProjectsGroup): TProjectsGroupOf[] {
  if (group === "nessuno") return [{ key: "tutti", client: null, kind: null, items }];
  const groups = new Map<string, TProjectsGroupOf>();
  for (const item of items) {
    const key = group === "cliente" ? (item.row.client?.id ?? "senza") : (item.row.kind ?? "senza");
    const found = groups.get(key) ?? {
      key,
      client: group === "cliente" ? item.row.client : null,
      kind: group === "tipo" ? item.row.kind : null,
      items: [],
    };
    found.items.push(item);
    groups.set(key, found);
  }
  const name = (one: TProjectsGroupOf) =>
    one.key === "senza" ? LAST : plain(group === "cliente" ? (one.client?.name ?? "") : (one.kind ?? ""));
  return orderBy([...groups.values()], [name]);
}
