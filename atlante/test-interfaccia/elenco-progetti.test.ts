/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The list of projects (compito 03, pezzo 6; regole_progetti.py of zeta3-progetti, "Controlli prima di dire che è
 * finito"): the quick filters, the order and the groups, with the invented projects of the designs.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { filterProjects, groupProjects, mineIsOn, projectsOptions, sortProjects } from "@/atlante/projects-list";
import type { TAtlanteProjectRow, TProjectItem } from "@/atlante/projects-list";
import type { AtlanteClientService } from "@/atlante/services/client.service";
import type { AtlanteProjectService } from "@/atlante/services/project.service";
import { AtlanteClientStore } from "@/atlante/store/client.store";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const CLIENTS = {
  ALFB: { id: "alfb", code: "ALFB", name: "Alfa Biscotti", color: "#E5484D" },
  BTMD: { id: "btmd", code: "BTMD", name: "Beta Moda", color: "#8E4EC6" },
  DLTV: { id: "dltv", code: "DLTV", name: "Delta Vini", color: "#3E63DD" },
  GMPL: { id: "gmpl", code: "GMPL", name: "Gamma Palestre", color: "#46A758" },
};

function item(
  name: string,
  client: keyof typeof CLIENTS | null,
  kind: string,
  numbers: Partial<TAtlanteProjectRow> = {},
  archived = false
): TProjectItem {
  return {
    project: { id: name, name, archived_at: archived ? "2026-10-20T10:00:00Z" : null },
    row: {
      id: name,
      member: true,
      client: client ? CLIENTS[client] : null,
      template: null,
      kind,
      continuous: kind !== "Brand",
      account: "davide",
      limited: false,
      people: ["giulia", "elena"],
      open: 3,
      late: 0,
      release: null,
      release_text: null,
      done: 1,
      total: 4,
      month: "ottobre",
      progress_text: "1 di 4 fatte a ottobre",
      progress_short: "1 di 4 a ottobre",
      chosen_image: false,
      ...numbers,
    },
  };
}

// regole_progetti.PROGETTI: the seven invented projects of the designs, and one of Virginia's elsewhere.
const ITEMS = [
  item("Gamma Palestre · Brand", "GMPL", "Brand", { late: 2, open: 12, done: 18, total: 30 }),
  item("Delta Vini · Video", "DLTV", "Video", { late: 1, release: "2026-11-03" }),
  item("Alfa Biscotti · Video", "ALFB", "Video", { release: "2026-10-30" }),
  item("Beta Moda · Social", "BTMD", "Social", { release: "2026-10-27" }),
  item("Alfa Biscotti · Social", "ALFB", "Social", { late: 1, done: 9, total: 14, release: "2026-10-29" }),
  item("Delta Vini · Social", "DLTV", "Social", { release: "2026-11-02" }),
  item("Gamma Palestre · ADV", "GMPL", "ADV", { member: false, done: 4, total: 7 }),
  item("Interno", null, "Grafica"),
  item("Beta Moda · Sito vecchio", "BTMD", "Sito", {}, true),
];

function options(change: Partial<typeof projectsOptions> = {}) {
  return Object.assign(Object.create(Object.getPrototypeOf(projectsOptions)), {
    ...projectsOptions,
    mine: false,
    clients: [],
    kinds: [],
    archived: false,
    account: null,
    worker: null,
    search: "",
    ...change,
  }) as typeof projectsOptions;
}

const names = (items: TProjectItem[]) => items.map((one) => one.project.name);
const refuse = () => Promise.reject(new Error("403"));

describe("Elenco progetti (pezzo 6)", () => {
  it("I miei progetti: on at the start, off for the admin", () => {
    expect(mineIsOn({ mine: null }, false)).toBe(true);
    expect(mineIsOn({ mine: null }, true)).toBe(false);
    expect(mineIsOn({ mine: true }, true)).toBe(true);
    // The admin sees also the projects he is not in; with "I miei progetti" only his.
    expect(names(filterProjects(ITEMS, options({ mine: null }), true))).toContain("Gamma Palestre · ADV");
    expect(names(filterProjects(ITEMS, options({ mine: true }), true))).not.toContain("Gamma Palestre · ADV");
  });

  it("the archived projects only with Archiviati, and then only them", () => {
    expect(names(filterProjects(ITEMS, options(), true))).not.toContain("Beta Moda · Sito vecchio");
    expect(names(filterProjects(ITEMS, options({ archived: true }), true))).toEqual(["Beta Moda · Sito vecchio"]);
  });

  it("filter Cliente Beta Moda: only its projects; Tipo Video: only the Video ones", () => {
    expect(names(filterProjects(ITEMS, options({ clients: ["btmd"] }), true))).toEqual(["Beta Moda · Social"]);
    const videos = names(filterProjects(ITEMS, options({ kinds: ["Video"] }), true));
    expect(videos).toHaveLength(2);
    expect(videos).toEqual(expect.arrayContaining(["Alfa Biscotti · Video", "Delta Vini · Video"]));
  });

  it("the search finds the name, the client and its code, without accents", () => {
    expect(names(filterProjects(ITEMS, options({ search: "gamma" }), true))).toHaveLength(2);
    expect(names(filterProjects(ITEMS, options({ search: "dltv" }), true))).toHaveLength(2);
    expect(
      names(filterProjects([item("Caffè Rossi · Social", null, "Social")], options({ search: "caffe" }), true))
    ).toHaveLength(1);
  });

  it("order: by client in alphabetical order, then by name; without client at the end", () => {
    expect(names(sortProjects(filterProjects(ITEMS, options(), true), "cliente", false, (id) => id))).toEqual([
      "Alfa Biscotti · Social",
      "Alfa Biscotti · Video",
      "Beta Moda · Social",
      "Delta Vini · Social",
      "Delta Vini · Video",
      "Gamma Palestre · ADV",
      "Gamma Palestre · Brand",
      "Interno",
    ]);
  });

  it("a click on In ritardo orders from the project with more late tasks; a second click turns it around", () => {
    const late = sortProjects(ITEMS, "ritardo", false, (id) => id);
    expect(late[0].project.name).toBe("Gamma Palestre · Brand");
    expect(late.slice(1, 3).map((one) => one.row.late)).toEqual([1, 1]);
    const back = sortProjects(ITEMS, "ritardo", true, (id) => id);
    expect(back[back.length - 1].project.name).toBe("Gamma Palestre · Brand");
    // The next release: the nearest first, the ones without at the end.
    const release = sortProjects(filterProjects(ITEMS, options(), true), "uscita", false, (id) => id);
    expect(release[0].project.name).toBe("Beta Moda · Social");
    expect(release[release.length - 1].row.release).toBeNull();
  });

  it("a third click on the title of a column goes back to the order by client", () => {
    const store = projectsOptions;
    store.sort = "cliente";
    store.sortDown = false;
    store.sortBy("ritardo");
    expect([store.sort, store.sortDown]).toEqual(["ritardo", false]);
    store.sortBy("ritardo");
    expect([store.sort, store.sortDown]).toEqual(["ritardo", true]);
    store.sortBy("ritardo");
    expect([store.sort, store.sortDown]).toEqual(["cliente", false]);
    // On Cliente itself the clicks go from A to Z and back.
    store.sortBy("cliente");
    expect([store.sort, store.sortDown]).toEqual(["cliente", true]);
    store.sortBy("cliente");
    expect([store.sort, store.sortDown]).toEqual(["cliente", false]);
  });

  it("the list grouped by client: alphabetical, Senza cliente at the end; by kind of work", () => {
    const groups = groupProjects(
      sortProjects(filterProjects(ITEMS, options(), true), "cliente", false, (id) => id),
      "cliente"
    );
    expect(groups.map((group) => group.client?.name ?? "senza")).toEqual([
      "Alfa Biscotti",
      "Beta Moda",
      "Delta Vini",
      "Gamma Palestre",
      "senza",
    ]);
    expect(groups[0].items).toHaveLength(2);
    const kinds = groupProjects(filterProjects(ITEMS, options(), true), "tipo");
    expect(kinds.map((group) => group.kind)).toEqual(["ADV", "Brand", "Grafica", "Social", "Video"]);
    expect(groupProjects(ITEMS, "nessuno")).toHaveLength(1);
  });

  it("the choices are remembered for each person", () => {
    const stored: Record<string, string> = {};
    const storage = {
      getItem: (key: string) => stored[key] ?? null,
      setItem: (key: string, value: string) => {
        stored[key] = value;
      },
    };
    Object.defineProperty(globalThis, "window", { value: { localStorage: storage }, configurable: true });
    projectsOptions.load("virginia");
    projectsOptions.set("view", "elenco");
    projectsOptions.toggle("clients", "btmd");
    projectsOptions.load("rick");
    expect(projectsOptions.view).toBe("schede");
    expect(projectsOptions.clients).toEqual([]);
    projectsOptions.load("virginia");
    expect(projectsOptions.view).toBe("elenco");
    expect(projectsOptions.clients).toEqual(["btmd"]);
  });

  it("never Plane's photos at random in a new project", () => {
    const utils = readFileSync(`${ROOT}apps/web/components/projects/create/utils.ts`, "utf8");
    expect(utils).not.toContain("getRandomCoverImage");
    expect(utils).toContain("cover_image_url: undefined");
  });

  it("a guest gets the clients of their projects from the list, never the list of the clients", async () => {
    // Prova del pezzo 6: for Fabio the squares of the menu were empty, because the clients are refused to a guest.
    const clientService = { getClients: refuse, getProjectClients: refuse } as unknown as AtlanteClientService;
    const alfa = { ...CLIENTS.ALFB, images: { simbolo: "abc123" } };
    const rows = [
      { ...item("Alfa Biscotti: video", "ALFB", "Video").row, id: "p1", client: alfa, limited: true },
      { ...item("Alfa Biscotti: social", "ALFB", "Social").row, id: "p2", client: alfa, limited: true },
      { ...item("Interno", null, "Grafica").row, id: "p3" },
    ];
    const projectService = { getProjectsList: () => Promise.resolve(rows) } as unknown as AtlanteProjectService;
    const store = new AtlanteClientStore(clientService, projectService);
    await store.fetchClientsOfMyProjects("zeta3-prova");
    expect(store.getProjectClientId("p1")).toBe("alfb");
    expect(store.getProjectClientId("p3")).toBeUndefined();
    expect(store.getClientById("alfb")?.images?.simbolo).toBe("abc123");
    expect(Object.keys(store.clientMap)).toEqual(["alfb"]);
    // Nothing else of the client: no contact, no notes.
    expect(store.getClientById("alfb")?.email).toBe("");
    expect(store.getClientById("alfb")?.internal_notes).toBe("");
  });

  it("a guest who sees only their own tasks: empty cells, not 0 and Nessuna, and at the end in the order", () => {
    // The server sends no number for them (riprova del pezzo 6).
    const hidden = { limited: true, open: null, late: null, done: null, total: null, month: null };
    const guest = item("Alfa Biscotti · Video ospite", "ALFB", "Video", { ...hidden, progress_text: "" });
    const all = [...ITEMS, guest];
    for (const sort of ["aperte", "ritardo", "avanzamento"] as const) {
      const sorted = sortProjects(all, sort, false, (id) => id);
      expect(sorted[sorted.length - 1].project.name, sort).toBe(guest.project.name);
    }
    const table = readFileSync(`${ROOT}apps/web/atlante/components/projects/projects-table.tsx`, "utf8");
    expect(table).toContain("{row.limited ? null : row.open}");
    expect(table).toContain("{row.limited ? null : row.late}");
    expect(table).toContain('{row.limited ? null : (row.release_text ?? t("atlante.projects.no_release"))}');
    const sheet = readFileSync(`${ROOT}apps/web/atlante/components/clients/client-projects.tsx`, "utf8");
    expect(sheet).toContain("{!project.limited && <ProgressBar row={project} />}");
  });

  it("one open task is singular: 1 aperta, 1 di 4 fatta", () => {
    const texts = JSON.parse(readFileSync(`${ROOT}packages/i18n/src/locales/it/atlante.json`, "utf8"));
    const { atlante } = texts;
    expect(atlante.projects.open).toBe("{count, plural, one {# aperta} other {# aperte}}");
    expect(atlante.client.projects.open_issues).toBe("{count, plural, one {# aperta} other {# aperte}}");
    expect(atlante.home.state.done).toContain("one {# di {total} fatta}");
    expect(atlante.sheet.sub_tasks_done).toContain("one {# di {total} fatta}");
  });

  it("the projects page says why when the server refuses, never a waiting without end", () => {
    const page = readFileSync(`${ROOT}apps/web/atlante/components/projects/projects-page.tsx`, "utf8");
    expect(page).toContain("isLoading: !error");
    expect(page).toContain("<Failed why={failed}");
  });

  it("the screen-reader labels of the menu in Italian", () => {
    const files = [
      "components/sidebar/resizable-sidebar.tsx",
      "components/workspace/sidebar/sidebar-menu-items.tsx",
      "components/workspace/sidebar/projects-list.tsx",
    ];
    for (const file of files) {
      const text = readFileSync(`${ROOT}apps/web/${file}`, "utf8");
      for (const english of ["Main sidebar", "Resize sidebar", "aria_labels.app_sidebar"]) {
        expect(text, `${file}: ${english}`).not.toContain(english);
      }
    }
  });

  it("no English in the Plane windows the list opens", () => {
    for (const file of ["delete-project-modal.tsx", "archive-restore-modal.tsx", "join-project-modal.tsx"]) {
      const text = readFileSync(`${ROOT}apps/web/components/project/${file}`, "utf8");
      for (const english of ["Delete project", "Restore success", "Join Project", "Cancel", "Are you sure"]) {
        expect(text, `${file}: ${english}`).not.toContain(english);
      }
    }
  });
});
