/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Closing a task in Fatto (compito 03, pezzo 7; docs/proposta-chiudere-e-duplicare.md, "Tempi" and the controls):
 * what the notice says, the times, the texts in Italian.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { CLOSING, NOTICE_AFTER_FLIGHT, closesTask, closingDescription, closingOfUpdate } from "@/atlante/closing";
import { closingTwins } from "@/atlante/task-sheet";
import type { TAtlanteClosing } from "@/atlante/types";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");
const HISTORY = "Lo Storico lo scrive.";
const at = (seconds: number) => new Date(Date.UTC(2026, 10, 6, 10, 0, seconds)).toISOString();

const inOrder: TAtlanteClosing = {
  code: "ALFV-9",
  name: "Video intervista al fondatore",
  from: "Schedulato o pubblicato",
  skipped: [],
  skipped_text: "",
  corrections: 0,
  subtasks: 0,
  channels: null,
  open_text: "",
  in_order: true,
  faust: true,
};

describe("Chiudere in Fatto", () => {
  it("closes only going into Fatto from a phase that is not", () => {
    expect(closesTask("started", "completed")).toBe(true);
    expect(closesTask("unstarted", "completed")).toBe(true);
    expect(closesTask("completed", "completed")).toBe(false);
    expect(closesTask("started", "started")).toBe(false);
    expect(closesTask("started", "cancelled")).toBe(false);
  });

  it("says the title when everything is in order, what is missing otherwise", () => {
    expect(closingDescription(inOrder, "x", HISTORY)).toBe("Video intervista al fondatore");
    const skipped = {
      ...inOrder,
      skipped: ["Approvazione cliente", "Schedulato o pubblicato"],
      skipped_text: "Ha saltato Approvazione cliente e Schedulato o pubblicato.",
      in_order: false,
      faust: false,
    };
    expect(closingDescription(skipped, "x", HISTORY)).toBe(
      "Ha saltato Approvazione cliente e Schedulato o pubblicato. Lo Storico lo scrive."
    );
    const open = { ...inOrder, corrections: 2, open_text: "Restano 2 correzioni senza spunta.", in_order: false };
    expect(closingDescription(open, "x", HISTORY)).toBe("Restano 2 correzioni senza spunta. Lo Storico lo scrive.");
    // Without an answer from the server: the plain notice with the title.
    expect(closingDescription(null, "Reel castagne arrosto", HISTORY)).toBe("Reel castagne arrosto");
  });

  it("keeps the times of the design: under a second, the notice for 5 seconds", () => {
    expect([CLOSING.tick, CLOSING.pause, CLOSING.fly, CLOSING.squareGreen, CLOSING.halo]).toEqual([
      240, 80, 200, 600, 900,
    ]);
    expect(NOTICE_AFTER_FLIGHT).toBe(520);
    expect(CLOSING.notice).toBe(5000);
  });

  it("has its texts in Italian, with the words of the design", () => {
    const italian = JSON.parse(read("packages/i18n/src/locales/it/atlante.json")).atlante;
    expect(italian.closing.done.replace("{code}", "ALFV-9")).toBe("ALFV-9 è fatta");
    expect(italian.closing.close_in.replace("{phase}", "Fatto")).toBe("Chiudi in Fatto");
    expect(italian.closing.history_says).toBe(HISTORY);
    expect(italian.preferences.faust_title).toBe("Festeggia con Faust");
    expect(Object.values(italian.preferences.faust_choice)).toEqual(["Sempre", "Nei momenti speciali", "Mai"]);
  });

  it("waits for the save before the notice and Faust, on the bar and in the open column", () => {
    expect(read("apps/web/hooks/use-group-dragndrop.ts")).toContain("rememberSave(issueId, save)");
    expect(read("apps/web/components/issues/issue-layouts/kanban/kanban-group.tsx")).toContain(
      "atlanteClosing.closeInColumn(source, destination, handleOnDrop)"
    );
    expect(read("apps/web/atlante/components/board/closed-phases.tsx")).toContain("void closeTask({");
    const flow = read("apps/web/atlante/closing.ts");
    expect(flow.indexOf("await move()")).toBeLessThan(flow.indexOf("showClosingNotice({ closing"));
    expect(flow).toContain("if (!(await saved(issueId))) return false;");
  });

  it("shows a closing and a reopening as one line, and every other change of phase", () => {
    const line = (id: string, field: string, seconds: number, rest: Record<string, string> = {}) => ({
      id,
      field,
      actor: "davide",
      created_at: at(seconds),
      comment: undefined as string | undefined,
      old_value: undefined as string | undefined,
      new_value: undefined as string | undefined,
      ...rest,
    });
    const all = [
      line("p0", "state", 0, { old_value: "In montaggio", new_value: "Revisione interna" }),
      line("a1", "atlante_task", 30, {
        comment: "ha chiuso la task, da Revisione interna. Ha saltato Approvazione cliente.",
      }),
      line("p1", "state", 31, { old_value: "Revisione interna", new_value: "Fatto" }),
      line("p2", "state", 40, { old_value: "Fatto", new_value: "Annullato" }),
      line("a3", "atlante_task", 50, { comment: "ha riaperto la task: torna nella fase Revisione interna." }),
      line("p3", "state", 51, { old_value: "Annullato", new_value: "Revisione interna" }),
      line("p4", "state", 52, { old_value: "Fatto", new_value: "Revisione interna", actor: "giulia" }),
    ];
    // Only Plane's twins of Atlante's two lines; the move into Revisione interna before, into Annullato after and
    // Giulia's own move stay.
    expect(closingTwins(all)).toEqual(new Set(["p1", "p3"]));
  });

  it("le righe scritte prima del 10 novembre (torna in ...) nascondono ancora la riga gemella di Plane", () => {
    const base = { actor: "rick", old_value: undefined as string | undefined };
    const all = [
      {
        ...base,
        id: "a1",
        field: "atlante_task",
        created_at: at(0),
        comment: "ha riaperto la task: torna in In montaggio.",
        new_value: undefined as string | undefined,
      },
      {
        ...base,
        id: "p1",
        field: "state",
        created_at: at(1),
        comment: undefined,
        old_value: "Fatto",
        new_value: "In montaggio",
      },
    ];
    expect(closingTwins(all)).toEqual(new Set(["p1"]));
  });
});

describe("l'avviso con Annulla in ogni modo di chiudere (Rick, 15 novembre)", () => {
  const GROUPS: Record<string, string> = {
    script: "unstarted",
    revisione: "started",
    fatto: "completed",
    annullato: "cancelled",
  };
  const root = {
    state: { getStateById: (id: string | null | undefined) => (id && GROUPS[id] ? { group: GROUPS[id] } : undefined) },
    projectRoot: { project: { getProjectIdentifierById: () => "DLVV" } },
  };
  const task = { id: "t1", name: "Montaggio reel listino", state_id: "revisione", sort_order: 4500, sequence_id: 1 };
  const skipped: TAtlanteClosing = {
    ...inOrder,
    code: "DLVV-1",
    name: "Montaggio reel listino",
    skipped: ["Approvazione cliente", "Schedulato o pubblicato"],
    skipped_text: "Ha saltato Approvazione cliente e Schedulato o pubblicato.",
    subtasks: 1,
    open_text: "Resta 1 sotto-task da fare.",
    in_order: false,
    faust: false,
  };
  type TShown = Parameters<NonNullable<NonNullable<Parameters<typeof closingOfUpdate>[5]>["show"]>>[0];
  const fakes = (closing: TAtlanteClosing | null) => {
    const asked: string[][] = [];
    const shown: TShown[] = [];
    return {
      asked,
      shown,
      options: {
        ask: (...args: string[]) => {
          asked.push(args);
          return Promise.resolve(closing);
        },
        show: (notice: TShown) => void shown.push(notice),
        t: (key: string) => key,
      },
    };
  };

  it("dal menu Fase della scheda e dal campo Fase dell'Elenco: stesso avviso giallo, con quello che manca", async () => {
    // I due modi salvano con lo stesso aggiornamento della task: {state_id: Fatto}.
    const { asked, shown, options } = fakes(skipped);
    const after = closingOfUpdate(root, "zeta3-prova", "p1", task, { state_id: "fatto" }, options);
    expect(after).not.toBeNull();
    expect(asked).toEqual([["zeta3-prova", "p1", "t1", "revisione", "fatto"]]);
    const undone: unknown[] = [];
    await after?.((back) => void undone.push(back));
    expect(shown).toHaveLength(1);
    expect(shown[0].closing).toBe(skipped);
    expect(shown[0].name).toBe("Montaggio reel listino");
    expect(shown[0].code).toBe("DLVV-1");
    expect(closingDescription(shown[0].closing, shown[0].name, HISTORY)).toBe(
      "Ha saltato Approvazione cliente e Schedulato o pubblicato. Resta 1 sotto-task da fare. Lo Storico lo scrive."
    );
    // Annulla: di nuovo nella fase e nel punto da cui veniva.
    shown[0].onUndo();
    expect(undone).toEqual([{ state_id: "revisione", sort_order: 4500 }]);
  });

  it("tutto in ordine: l'avviso verde, con Faust se la sua scelta lo dice", async () => {
    const { shown, options } = fakes(inOrder);
    await closingOfUpdate(
      root,
      "zeta3-prova",
      "p1",
      { ...task, state_id: "script" },
      { state_id: "fatto" },
      options
    )?.(() => undefined);
    expect(shown[0].closing?.in_order).toBe(true);
    expect(shown[0].closing?.faust).toBe(true);
  });

  it("se il server non risponde in tempo l'avviso c'è lo stesso, con Annulla", async () => {
    const { shown, options } = fakes(null);
    await closingOfUpdate(root, "zeta3-prova", "p1", task, { state_id: "fatto" }, options)?.(() => undefined);
    expect(shown).toHaveLength(1);
    expect(shown[0].closing).toBeNull();
    expect(shown[0].code).toBe("DLVV-1");
  });

  it("solo le chiusure: non gli altri cambi di fase, non le riaperture, non gli altri campi", () => {
    const { asked, options } = fakes(inOrder);
    const none = (before: typeof task | undefined, data: { state_id?: string | null }) =>
      closingOfUpdate(root, "zeta3-prova", "p1", before, data, options);
    expect(none(task, { state_id: "script" })).toBeNull();
    expect(none(task, { state_id: "annullato" })).toBeNull();
    expect(none({ ...task, state_id: "fatto" }, { state_id: "revisione" })).toBeNull(); // Annulla, o una riapertura
    expect(none({ ...task, state_id: "fatto" }, { state_id: "fatto" })).toBeNull();
    expect(none(task, {})).toBeNull();
    expect(none(task, { state_id: null })).toBeNull();
    expect(none(undefined, { state_id: "fatto" })).toBeNull();
    expect(asked).toEqual([]);
  });

  it("ogni vista salva dallo stesso punto: Elenco, Tabella, Sezioni, viste, Tutte le task, Il tuo lavoro, scheda", () => {
    const base = read("apps/web/store/issue/helpers/base-issues.store.ts");
    const update = base.slice(base.indexOf("async issueUpdate("), base.indexOf("async removeIssue("));
    // Chiesto prima di salvare, mostrato solo a salvataggio riuscito; Annulla ripassa dallo stesso aggiornamento.
    expect(update.indexOf("closingOfUpdate(this.rootIssueStore.rootStore")).toBeGreaterThan(0);
    expect(update.indexOf("closingOfUpdate(")).toBeLessThan(update.indexOf("await this.issueService.patchIssue("));
    expect(update.indexOf("await this.issueService.patchIssue(")).toBeLessThan(update.indexOf("void closed?.("));
    expect(update).toContain("void closed?.((back) => this.issueUpdate(workspaceSlug, projectId, issueId, back));");
    for (const store of ["project", "module", "cycle", "project-views", "workspace", "profile"])
      expect(read(`apps/web/store/issue/${store}/issue.store.ts`), store).toContain("updateIssue = this.issueUpdate;");
    // La scheda (menu Fase) salva dall'elenco del progetto.
    const sheet = read("apps/web/store/issue/issue-details/issue.store.ts");
    expect(sheet).toContain("currentStore.updateIssue(workspaceSlug, projectId, issueId, data)");
  });

  it('un avviso solo: la card lasciata su Fatto, "Passa a Fatto" e il cerchio hanno già il loro', () => {
    const closing = read("apps/web/atlante/closing.ts");
    // Il trascinamento (barra e colonna aperta) segna la chiusura come sua prima di muovere la card.
    const whole = closing.slice(closing.indexOf("export async function closeTask("));
    expect(whole.indexOf("ownClosings.add(issueId);")).toBeGreaterThan(0);
    expect(whole.indexOf("ownClosings.add(issueId);")).toBeLessThan(whole.indexOf("await move();"));
    expect(whole).toContain("ownClosings.delete(issueId);");
    expect(closing).toContain("ownClosings.has(before.id)");
    expect(read("apps/web/atlante/components/board/closed-phases.tsx")).toContain("void closeTask({");
    expect(read("apps/web/atlante/components/board/column-closing.ts")).toContain("void closeTask({");
    // "Passa a Fatto" e il cerchio chiudono dal server, senza l'aggiornamento della task: mostrano il loro avviso.
    expect(read("apps/web/atlante/components/task-sheet/header.tsx")).toContain("showClosingNotice({");
    expect(read("apps/web/atlante/components/home/use-pending-passes.ts")).toContain("showClosingNotice({");
  });

  it("più task insieme: l'aggiornamento di molte task di Plane non passa di qui (scelta da confermare)", () => {
    const base = read("apps/web/store/issue/helpers/base-issues.store.ts");
    const bulk = base.slice(base.indexOf("bulkUpdateProperties = async"), base.indexOf("async updateIssueDates("));
    expect(bulk).not.toContain("closingOfUpdate");
  });
});
