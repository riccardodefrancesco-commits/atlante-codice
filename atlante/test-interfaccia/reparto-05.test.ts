/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Bacheca di reparto "Produzione video" and the views of the Sfera (compito 03, pezzo 9;
 * docs/proposta-bacheca-di-reparto.md of zeta3-progetti): when the columns can be the real phases, when the screen is
 * no longer the saved view, where a card can be left, what a task made from a view takes, the label "Scegli editor e
 * urgenza" and the texts.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { cardLabel } from "@/atlante/card-label";
import { cellOrder } from "@/atlante/sfera";
import { editorsFirst } from "@/atlante/phase-rules";
import type { TCardFacts } from "@/atlante/card-label";
import { draftSferaOptions } from "@/atlante/sfera-options";
import {
  ALL_WORK,
  canLeaveOn,
  canShowPhases,
  copyName,
  copyOfView,
  filterCount,
  firstProjectOfViewTask,
  inPhase,
  nameProblem,
  newTaskFacts,
  phaseColumns,
  settingsOf,
  shownColumns,
  targetState,
  viewChanged,
} from "@/atlante/sfera-views";
import type { TAtlantePhaseColumn, TAtlanteSferaViewSettings } from "@/atlante/types";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

const PRODUZIONE_VIDEO: TAtlanteSferaViewSettings = {
  ...ALL_WORK,
  columns: "fasi",
  rows: "persona",
  workType: "video",
  closedPhases: ["script", "approvazione_script", "approvazione_cliente", "pubblicazione", "fatto"],
};
const saved = (settings = PRODUZIONE_VIDEO, filters: Record<string, unknown> = {}) => ({ settings, filters });

/** A column, a card and what else the checks below need. */
const column = (key: string, group = "started"): TAtlantePhaseColumn => ({ key, name: key, group, color: "#000" });
const card = (project_id: string, atlante_phase: string) => ({
  id: `${project_id}-${atlante_phase}`,
  project_id,
  atlante_phase,
});
const viewTask = (mustChoose: boolean) => ({ mustChoose });
const facts = (more: Partial<TCardFacts> = {}): TCardFacts => ({
  priority: "medium",
  closed: false,
  toAssign: false,
  approvalStatus: null,
  approvalConsent: null,
  approvalDue: null,
  roundsUsed: 0,
  roundsIncluded: 2,
  reviewOpen: false,
  seenIds: [],
  reviewerIds: [],
  ...more,
});
const keys = (node: unknown, prefix = ""): string[] =>
  node && typeof node === "object"
    ? Object.entries(node).flatMap(([key, value]) => keys(value, `${prefix}${key}.`))
    : [prefix.slice(0, -1)];
const texts = (node: unknown): string[] =>
  node && typeof node === "object" ? Object.values(node).flatMap(texts) : [String(node)];

describe("Colonne: Momenti o Fasi (controllo 7)", () => {
  it("le fasi si possono scegliere solo con un tipo di lavoro", () => {
    expect(canShowPhases("video")).toBe(true);
    expect(canShowPhases(null)).toBe(false);
    expect(canShowPhases(undefined)).toBe(false);
  });

  it("senza un tipo di lavoro le colonne tornano i momenti, anche se la persona aveva scelto Fasi", () => {
    expect(shownColumns("fasi", "video")).toBe("fasi");
    expect(shownColumns("fasi", null)).toBe("momenti");
    expect(shownColumns("momenti", "video")).toBe("momenti");
  });

  it("una vista salva le colonne che si vedono davvero", () => {
    const draft = draftSferaOptions({ ...PRODUZIONE_VIDEO, workType: null });
    expect(settingsOf(draft).columns).toBe("momenti");
    draft.set("workType", "video");
    expect(settingsOf(draft).columns).toBe("fasi");
  });
});

describe('"Hai cambiato <vista>" (controlli 3 e 13)', () => {
  it("riaprendo la vista, filtro, colonne, righe e fasi chiuse sono quelli salvati", () => {
    const screen = draftSferaOptions(PRODUZIONE_VIDEO);
    expect(settingsOf(screen)).toEqual(PRODUZIONE_VIDEO);
    expect(viewChanged(saved(), settingsOf(screen), {})).toBe(false);
  });

  it("cambiare il filtro Consegna fa comparire la barra; rimetterlo la toglie", () => {
    const screen = draftSferaOptions(PRODUZIONE_VIDEO);
    screen.set("delivery", "ritardo");
    expect(viewChanged(saved(), settingsOf(screen), {})).toBe(true);
    // Annulla rimette i filtri salvati.
    screen.applyView("vista", PRODUZIONE_VIDEO);
    expect(viewChanged(saved(), settingsOf(screen), {})).toBe(false);
  });

  it("contano anche persona, clienti, righe, colonne e una fase chiusa o aperta a mano", () => {
    const changes: ((screen: ReturnType<typeof draftSferaOptions>) => void)[] = [
      (screen) => screen.set("executor", "virginia"),
      (screen) => screen.toggleClient("alfa"),
      (screen) => screen.set("rows", "cliente"),
      (screen) => screen.set("columns", "momenti"),
      (screen) => screen.togglePhase("montaggio"),
      (screen) => screen.togglePhase("fatto"),
      (screen) => screen.set("workType", "post"),
    ];
    for (const change of changes) {
      const screen = draftSferaOptions(PRODUZIONE_VIDEO);
      change(screen);
      expect(viewChanged(saved(), settingsOf(screen), {})).toBe(true);
    }
  });

  it("non conta l'ordine degli elenchi, né la vista scelta con i pulsanti in alto", () => {
    const screen = draftSferaOptions({ ...PRODUZIONE_VIDEO, clients: ["beta", "alfa"] });
    const view = saved({ ...PRODUZIONE_VIDEO, clients: ["alfa", "beta"], closedPhases: ["fatto", "script"] });
    screen.set("closedPhases", ["script", "fatto"]);
    expect(viewChanged(view, settingsOf(screen), {})).toBe(false);
    // "Come la mostra" sceglie solo come si apre la vista.
    screen.set("view", "tabella");
    expect(viewChanged(view, settingsOf(screen), {})).toBe(false);
  });

  it("contano i Filtri di Plane; nessun filtro e un filtro vuoto sono la stessa cosa", () => {
    const now = settingsOf(draftSferaOptions(PRODUZIONE_VIDEO));
    const urgent = { and: [{ priority__in: "urgent" }] };
    expect(viewChanged(saved(PRODUZIONE_VIDEO, {}), now, undefined)).toBe(false);
    expect(viewChanged(saved(PRODUZIONE_VIDEO, {}), now, urgent)).toBe(true);
    expect(viewChanged(saved(PRODUZIONE_VIDEO, urgent), now, urgent)).toBe(false);
    expect(viewChanged(saved(PRODUZIONE_VIDEO, urgent), now, {})).toBe(true);
    expect(filterCount(urgent)).toBe(1);
    expect(filterCount({})).toBe(0);
    expect(filterCount(undefined)).toBe(0);
  });
});

describe('"Tutto il lavoro" resta com\'era mentre si guarda una vista', () => {
  it("aprendo una vista le scelte di prima restano da parte, e tornano", () => {
    const screen = draftSferaOptions({ ...ALL_WORK, rows: "progetto", delivery: "oggi" });
    const urgent = { and: [{ priority__in: "urgent" }] };
    screen.openView("vista", PRODUZIONE_VIDEO, urgent);
    expect(screen.viewId).toBe("vista");
    expect(settingsOf(screen)).toEqual(PRODUZIONE_VIDEO);
    // Da una vista a un'altra quello che si tiene da parte è sempre "Tutto il lavoro".
    screen.openView("altra", { ...PRODUZIONE_VIDEO, workType: "post" }, {});
    expect(screen.backToAllWork()).toEqual(urgent);
    expect(screen.viewId).toBeNull();
    expect(settingsOf(screen)).toEqual({ ...ALL_WORK, rows: "progetto", delivery: "oggi" });
    // Senza niente da parte: la Sfera come nasce.
    screen.applyView("vista", PRODUZIONE_VIDEO);
    expect(screen.backToAllWork()).toEqual({});
    expect(settingsOf(screen)).toEqual(ALL_WORK);
  });
});

describe("Il nome di una vista", () => {
  const views = [
    { id: "1", name: "Produzione video" },
    { id: "2", name: "Produzione video (copia)" },
  ];

  it('"Duplica" di una vista condivisa parte da "Solo io" (Rick, 23 novembre)', () => {
    const shared = { name: "Produzione video", access: "sfera" as const, settings: ALL_WORK, filters: {} };
    const copy = copyOfView(shared, ["Produzione video"]);
    expect(copy.access).toBe("io");
    expect(copy.name).toBe("Produzione video (copia)");
    expect(copy.settings).toEqual(ALL_WORK);
  });

  it('"Duplica" propone un nome libero', () => {
    expect(copyName("Produzione video", ["Produzione video"])).toBe("Produzione video (copia)");
    expect(
      copyName(
        "Produzione video",
        views.map((view) => view.name)
      )
    ).toBe("Produzione video (copia 2)");
    // La copia di una copia non diventa "(copia) (copia)".
    expect(copyName("Produzione video (copia)", ["produzione VIDEO (COPIA)"])).toBe("Produzione video (copia 2)");
  });

  it('serve un nome, libero e non "Tutto il lavoro"', () => {
    expect(nameProblem("   ", views, "Tutto il lavoro")).toBe("empty");
    expect(nameProblem("produzione  VIDEO", views, "Tutto il lavoro")).toBe("taken");
    expect(nameProblem("tutto il lavoro", views, "Tutto il lavoro")).toBe("taken");
    expect(nameProblem("x".repeat(81), views, "Tutto il lavoro")).toBe("long");
    expect(nameProblem("Grafica della settimana", views, "Tutto il lavoro")).toBeNull();
    // Modificando una vista il suo nome resta suo.
    expect(nameProblem("Produzione video", views, "Tutto il lavoro", "1")).toBeNull();
  });
});

describe("La bacheca per fase", () => {
  const phases = { video: ["script", "girato", "montaggio"].map((key) => column(key)), post: [column("struttura")] };
  const states = {
    dlvv: { script: "s1", girato: "s2", montaggio: "s3", fatto: "s9" },
    albv: { script: "a1", girato: "a2", "stato:color correction": "a7", montaggio: "a3" },
  };

  it("le colonne sono le fasi del tipo di lavoro scelto, nell'ordine del percorso", () => {
    expect(phaseColumns(phases, "video").map((one) => one.key)).toEqual(["script", "girato", "montaggio"]);
    expect(phaseColumns(phases, "brand")).toEqual([]);
    expect(phaseColumns(undefined, "video")).toEqual([]);
    expect(phaseColumns(phases, null)).toEqual([]);
  });

  it("ogni card sta nella colonna della sua fase", () => {
    const cards = [card("dlvv", "girato"), card("albv", "girato"), card("albv", "montaggio")];
    expect(inPhase(cards, "girato").map((one) => one.id)).toEqual(["dlvv-girato", "albv-girato"]);
    expect(inPhase(cards, "script")).toEqual([]);
  });

  it("una card lasciata su una colonna prende la fase del suo progetto (controllo 10)", () => {
    expect(targetState(states, card("dlvv", "girato"), "montaggio")).toBe("s3");
    expect(targetState(states, card("albv", "girato"), "montaggio")).toBe("a3");
    expect(targetState(undefined, card("dlvv", "girato"), "montaggio")).toBeUndefined();
  });

  it("da una riga all'altra non si trascina: la card torna al suo posto (controllo 11)", () => {
    const reel = card("dlvv", "girato");
    expect(canLeaveOn(states, reel, { row: "persona-daniele" }, { row: "persona-daniele", phase: "montaggio" })).toBe(
      true
    );
    expect(canLeaveOn(states, reel, { row: "persona-daniele" }, { row: "persona-virginia", phase: "montaggio" })).toBe(
      false
    );
    expect(canLeaveOn(states, reel, { row: "persona-daniele" }, { row: "persona-virginia", phase: "girato" })).toBe(
      false
    );
    // Nella sua stessa colonna non succede niente.
    expect(canLeaveOn(states, reel, { row: "persona-daniele" }, { row: "persona-daniele", phase: "girato" })).toBe(
      false
    );
  });

  it("una fase fatta a mano in un altro progetto non prende le card degli altri (controllo 14)", () => {
    const own = { row: "persona-daniele", phase: "stato:color correction" };
    expect(canLeaveOn(states, card("albv", "girato"), { row: "persona-daniele" }, own)).toBe(true);
    expect(canLeaveOn(states, card("dlvv", "girato"), { row: "persona-daniele" }, own)).toBe(false);
  });
});

describe("Una task nuova da una vista (controlli 4 e 5)", () => {
  it("prende il tipo di lavoro della vista e il cliente, se la vista ne ha uno solo", () => {
    expect(newTaskFacts(PRODUZIONE_VIDEO)).toEqual({ workType: "video", clientId: null });
    expect(newTaskFacts({ workType: "brand", clients: ["gamma"] })).toEqual({ workType: "brand", clientId: "gamma" });
    expect(newTaskFacts({ workType: null, clients: ["alfa", "beta"] })).toEqual({ workType: null, clientId: null });
  });

  it("il progetto lo sceglie la persona: con più progetti la finestra si apre senza", () => {
    expect(firstProjectOfViewTask(viewTask(true), ["dlvv", "albv"])).toBe("");
    // Con un progetto solo non c'è niente da scegliere.
    expect(firstProjectOfViewTask(viewTask(false), ["dlvv"])).toBe("dlvv");
    // Fuori da una vista resta la finestra di Plane: il progetto della pagina, altrimenti il primo.
    expect(firstProjectOfViewTask(null, ["dlvv", "albv"], "albv")).toBe("albv");
    expect(firstProjectOfViewTask(null, ["dlvv", "albv"])).toBe("dlvv");
  });
});

describe('La card: "Scegli editor e urgenza"', () => {
  it("in Girato, senza editor, la card ha l'etichetta; scelto l'editor non più", () => {
    expect(cardLabel(facts({ chooseRole: "editor" }))).toEqual({ kind: "scegli", role: "editor" });
    expect(cardLabel(facts({ chooseRole: null }))).toBeNull();
    expect(cardLabel(facts())).toBeNull();
  });

  it("una sola etichetta: Urgente viene prima, una task chiusa non ne ha", () => {
    expect(cardLabel(facts({ chooseRole: "editor", priority: "urgent" }))).toEqual({ kind: "urgente" });
    expect(cardLabel(facts({ chooseRole: "editor", closed: true }))).toBeNull();
    // Viene prima del giro di revisione.
    expect(cardLabel(facts({ chooseRole: "editor", roundsUsed: 1 }))).toEqual({ kind: "scegli", role: "editor" });
  });
});

describe("I testi", () => {
  const italian = JSON.parse(read("packages/i18n/src/locales/it/atlante.json")).atlante;
  const english = JSON.parse(read("packages/i18n/src/locales/en/atlante.json")).atlante;

  it("le viste hanno gli stessi testi in italiano e in inglese", () => {
    expect(keys(italian.sfera.views).toSorted()).toEqual(keys(english.sfera.views).toSorted());
    expect(italian.card.choose.editor).toBe("Scegli editor e urgenza");
  });

  it("le parole dei disegni", () => {
    const views = italian.sfera.views;
    expect(views.all_work).toBe("Tutto il lavoro");
    expect([views.new, views.save_as_new]).toEqual(["Nuova vista", "Salva come nuova vista"]);
    expect([views.edit, views.duplicate, views.delete]).toEqual(["Modifica", "Duplica", "Elimina"]);
    expect([views.changed, views.save, views.undo_changes]).toEqual(["Hai cambiato", "Salva", "Annulla"]);
    expect([views.only_me, views.who_sees_sfera]).toEqual(["Solo io", "Chi vede la Sfera"]);
    expect([views.columns, views.columns_moments, views.columns_phases]).toEqual(["Colonne", "Momenti", "Fasi"]);
    expect(views.task.required).toBe("obbligatorio");
  });

  it("solo quello che c'è nella 0.5: niente scelta per nome né menu delle persone", () => {
    const all = texts(italian.sfera.views).join("\n");
    expect(all).not.toMatch(/Queste persone|Mettila nel loro menu|Avvisa anche/);
  });

  it("niente trattino lungo e le parole del glossario", () => {
    const all = texts(italian.sfera.views).join("\n");
    expect(all).not.toContain("—");
    expect(all).not.toMatch(/elemento di lavoro|work item|workspace|visualizzazion/i);
  });
});

describe("Il campo Editor (Rick, 16 novembre)", () => {
  it("nell'elenco prima gli editor del progetto, poi gli altri membri, senza doppioni", () => {
    expect(editorsFirst(["virginia"], ["marco", "virginia", "giulia"])).toEqual(["virginia", "marco", "giulia"]);
    expect(editorsFirst([], ["marco", "giulia"])).toEqual(["marco", "giulia"]);
    expect(editorsFirst(["virginia"], null)).toEqual(["virginia"]);
  });
});

const cellCard = (id: string, target_date: string | null, sequence_id: number) => ({ id, target_date, sequence_id });
const upperCode = (issue: { id: string }) => issue.id.toUpperCase();

describe("L'ordine delle card in una cella (pezzo 9, giro 2)", () => {
  it("prima le più in ritardo, poi per consegna, senza consegna in fondo, poi per codice: sempre lo stesso", () => {
    const cards = [
      cellCard("dlvv-1", "2026-11-02", 1),
      cellCard("albv-3", "2026-11-05", 3),
      cellCard("senza", null, 9),
      cellCard("albs-1", "2026-11-02", 1),
      cellCard("albv-1", "2026-11-02", 1),
      cellCard("gmpv-1", "2026-10-30", 1),
    ];
    const order = cellOrder(cards, upperCode).map((issue) => issue.id);
    expect(order).toEqual(["gmpv-1", "albs-1", "albv-1", "dlvv-1", "albv-3", "senza"]);
    expect(cellOrder(cards.toReversed(), upperCode).map((issue) => issue.id)).toEqual(order);
  });
});
