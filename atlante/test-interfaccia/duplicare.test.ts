/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Duplicare task e progetti (compito 03, pezzo 8; docs/proposta-chiudere-e-duplicare.md): the words of the notice,
 * the menu in the place of Plane's "Crea una copia", the three dots that never cover the client's code, the window
 * of the project with the Account.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  DUPLICATE_NOTICE,
  afterUndo,
  canUndoCopy,
  cleanProjectCode,
  copyNoticeTexts,
  projectCopyNeedsAccount,
  projectCopyReady,
  rolesSummary,
  withoutErrors,
} from "@/atlante/duplicate";
import type { TAtlanteCopy } from "@/atlante/duplicate";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");
const italian = JSON.parse(read("packages/i18n/src/locales/it/atlante.json")).atlante;
const english = JSON.parse(read("packages/i18n/src/locales/en/atlante.json")).atlante;

/** The Italian sentence of a key, with its values in place (no plurals here). */
const t = (key: string, params: Record<string, unknown> = {}) => {
  let text = key
    .replace(/^atlante\./, "")
    .split(".")
    .reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], italian);
  if (typeof text !== "string") return key;
  for (const [name, value] of Object.entries(params)) text = (text as string).replaceAll(`{${name}}`, String(value));
  return text as string;
};

const copy = (more: Partial<TAtlanteCopy> = {}): TAtlanteCopy => ({
  id: "c1",
  project_id: "p1",
  state_id: "s1",
  code: "ALFV-25",
  name: "Reel tutorial ricetta (copia)",
  phase: "Script",
  project_name: null,
  sub_tasks: [],
  ...more,
});

describe("l'avviso della copia", () => {
  it("Copia creata: ALFV-25, e sotto da dove riparte", () => {
    expect(copyNoticeTexts(copy(), t)).toEqual({
      title: "Copia creata: ALFV-25",
      description: "Riparte da Script, senza date. Commenti e Storico non si copiano.",
    });
  });

  it("in un altro progetto dice quale", () => {
    const elsewhere = copy({ code: "DLTV-17", project_name: "Delta Vini · Video" });
    expect(copyNoticeTexts(elsewhere, t).title).toBe("Copia creata in Delta Vini · Video: DLTV-17");
  });

  it("resta 5 secondi, con Apri e Annulla", () => {
    expect(DUPLICATE_NOTICE).toBe(5000);
    const source = read("apps/web/atlante/duplicate.ts");
    expect(source).toContain("timeout: DUPLICATE_NOTICE");
    expect(source.indexOf('t("atlante.duplicate.open")')).toBeLessThan(source.indexOf('t("atlante.duplicate.undo")'));
    expect(italian.duplicate.open).toBe("Apri");
    expect(italian.duplicate.undo).toBe("Annulla");
  });
});

describe("il menu della task", () => {
  const helper = read("apps/web/components/issues/issue-layouts/quick-action-dropdowns/helper.tsx");

  it("Duplica prende il posto di Crea una copia: un clic, nessuna finestra con (copy)", () => {
    expect(italian.duplicate.task).toBe("Duplica");
    expect(italian.duplicate.elsewhere).toBe("Duplica in un altro progetto");
    // The row of Plane that opened the window with the title "... (copy)" is never built.
    const at = helper.indexOf("const createCopyMenuItem");
    expect(helper.slice(at, at + 220)).toContain("if (atlanteDuplicate) return atlanteDuplicate.same;");
    const hook = read("apps/web/atlante/hooks/use-duplicate.ts");
    expect(hook).not.toContain("setCreateUpdateIssueModal");
    expect(hook).toContain("action: () => void duplicate(issue)");
  });

  it("in cima, e subito sotto Duplica in un altro progetto, in ogni elenco dove c'era la copia", () => {
    const lists = [
      "useProjectIssueMenuItems",
      "useWorkItemDetailMenuItems",
      "useAllIssueMenuItems",
      "useCycleIssueMenuItems",
      "useModuleIssueMenuItems",
    ];
    for (const name of lists) {
      const start = helper.indexOf(`export const ${name}`);
      const body = helper.slice(start, helper.indexOf("export const", start + 20));
      const rows = [...body.matchAll(/factory\.(create\w+MenuItem)\(/g)].map((match) => match[1]);
      expect(rows.slice(0, 3), name).toEqual([
        "createCopyMenuItem",
        "createDuplicateElsewhereMenuItem",
        "createUndoCopyMenuItem",
      ]);
    }
  });

  it("nessuna parola in inglese nei testi di Duplica", () => {
    const texts = Object.values(italian.duplicate).join(" | ");
    for (const word of ["copy", "Copy", "Make a", "Duplicate", "Undo", "Open"]) expect(texts).not.toContain(word);
    // The English file has the same keys, so nothing falls back to a missing text.
    expect(Object.keys(english.duplicate).toSorted()).toEqual(Object.keys(italian.duplicate).toSorted());
  });
});

describe("Annulla la copia nel menu della copia (Rick, 15 novembre)", () => {
  const hook = read("apps/web/atlante/hooks/use-duplicate.ts");

  it("solo per chi ha fatto la copia, finché il server dice che nessuno ci ha lavorato", () => {
    expect(canUndoCopy("rick", "rick")).toBe(true);
    expect(canUndoCopy("rick", "giulia")).toBe(false);
    // Una task che non è una copia, o una copia su cui qualcuno ha lavorato: il server non dice nessuno.
    expect(canUndoCopy(null, "rick")).toBe(false);
    expect(canUndoCopy(undefined, "rick")).toBe(false);
    expect(canUndoCopy("rick", undefined)).toBe(false);
    expect(hook).toContain("shouldRender: shouldRender && mine,");
    // Gli elenchi lo dicono per ogni task; la scheda aperta dal suo indirizzo lo chiede, una volta sola.
    expect(hook).toContain(
      "issue.atlante_copy_by === undefined ? asked === true : canUndoCopy(issue.atlante_copy_by, myId)"
    );
    expect(read("packages/types/src/issues/issue.ts")).toContain("atlante_copy_by?: string | null; // ATLANTE");
  });

  it("chiede prima di togliere, poi lo dice; la copia appena fatta ha subito la voce", () => {
    expect(italian.duplicate.undo_copy).toBe("Annulla la copia");
    expect(t("atlante.duplicate.undo_copy_title", { code: "ALBV-47" })).toBe("Annullare la copia ALBV-47?");
    expect(italian.duplicate.undo_copy_text).toContain("La task di partenza resta com'è.");
    expect(t("atlante.duplicate.undo_copy_done", { code: "ALBV-47" })).toBe("Copia annullata: ALBV-47");
    expect(hook).toContain("duplicateWindows.askUndo(code, issue.name, async () => {");
    expect(hook).toContain("updateIssue?.(copy.id, { atlante_copy_by: currentUser?.id ?? null });");
    // Rifiutata dal server (qualcuno ci ha lavorato): la voce sparisce dal menu.
    expect(hook).toContain("updateIssue?.(copy.id, { atlante_copy_by: null });");
    const host = read("apps/web/atlante/components/duplicate/host.tsx");
    expect(host).toContain("<ConfirmDialog");
    expect(host).toContain('t("atlante.duplicate.undo_copy_keep")');
  });

  it("l'avviso della copia resta di 5 secondi, con lo stesso Annulla", () => {
    expect(DUPLICATE_NOTICE).toBe(5000);
    expect(hook).toContain("showCopyNotice({ copy, onOpen: () => open(copy), onUndo: () => void undo(copy), t });");
  });

  it("le due voci di Duplica hanno icone diverse, come nel disegno: Copia e Progetti", () => {
    const items = hook.slice(hook.indexOf("same: {"), hook.indexOf("undoCopy: {"));
    expect(items).toContain("icon: CopyOutline,");
    expect(items).toContain("icon: ProjectsOutline,");
    expect(hook.slice(hook.indexOf("undoCopy: {"))).toContain("icon: UndoOutline,");
  });
});

describe("i tre puntini non coprono il codice del cliente (controllo 7)", () => {
  const card = read("apps/web/atlante/components/board/kanban-card.tsx");
  const row = card.slice(card.indexOf('data-atlante="card-first-row"') - 700, card.indexOf('data-atlante="card-menu"'));

  it("la prima riga si stringe di 30 px in 120 ms passando sopra, e resta così con il menu aperto", () => {
    expect(row).toContain("transition-[padding] duration-[120ms]");
    expect(row).toContain('"group-hover/kanban-block:pr-[30px]": !isMobile');
    expect(row).toContain('"has-[[aria-expanded=true]]:pr-[30px]": true');
    // Il codice del cliente sta nella riga che si stringe, prima dei puntini.
    expect(row.indexOf("AtlanteClientBadge")).toBeGreaterThan(0);
  });

  it("pulsante di 24 px a 8 px dall'angolo, con il bordo; trascinando non c'è", () => {
    expect(row).toContain("absolute -top-1 -right-1 flex size-6");
    expect(row).toContain("border border-subtle-1");
    expect(row).toContain("group-data-[dragging=true]/kanban-block:!hidden");
    expect(row).toContain('"group-data-[dragging=true]/kanban-block:pr-0": true');
  });

  it("è la card di tutte le bacheche con il menu: la disegna un pezzo solo", () => {
    const block = read("apps/web/components/issues/issue-layouts/kanban/block.tsx");
    expect(block).toContain("menu={{ quickActions, cardRef, customActionButton }}");
    expect(block).toContain("<AtlanteKanbanCard");
  });

  it("senza consegna la card lo dice, e anche la riga dell'Elenco", () => {
    expect(italian.card.delivery_to_set).toBe("Consegna da fissare");
    expect(card).toContain('placeholder={t("atlante.card.delivery_to_set")}');
    const list = read("apps/web/components/issues/issue-layouts/properties/all-properties.tsx");
    const due = list.slice(list.indexOf("{/* target/due date */}"), list.indexOf('"Pubblicazione", the second date'));
    expect(due).toContain('placeholder={t("atlante.card.delivery_to_set")}');
  });
});

describe("la finestra Duplica progetto", () => {
  it("senza Ruoli e persone, o se il progetto non ha un Account, serve l'Account (controllo 6)", () => {
    expect(projectCopyNeedsAccount(true, true)).toBe(false);
    expect(projectCopyNeedsAccount(false, true)).toBe(true);
    expect(projectCopyNeedsAccount(true, false)).toBe(true);
    const choices = { name: "Alfa Biscotti · Video (copia)", code: "LFBS2", roles: false, account: null };
    expect(projectCopyReady(choices, true)).toBe(false);
    expect(projectCopyReady({ ...choices, account: "davide" }, true)).toBe(true);
    expect(projectCopyReady({ ...choices, roles: true }, true)).toBe(true);
    expect(projectCopyReady({ ...choices, roles: true }, false)).toBe(false);
    // Senza nome o senza codice il pulsante resta spento.
    expect(projectCopyReady({ ...choices, roles: true, name: "  " }, true)).toBe(false);
    expect(projectCopyReady({ ...choices, roles: true, code: "" }, true)).toBe(false);
    const dialog = read("apps/web/atlante/components/duplicate/project-dialog.tsx");
    expect(dialog).toContain("disabled={!ready}");
  });

  it("l'errore sotto un campo sparisce appena il campo cambia (prova del 15 novembre)", () => {
    const errors = { codice: "Questo codice è già di un altro progetto: deve essere unico.", nome: "C'è già." };
    expect(withoutErrors(errors, ["codice"])).toEqual({ nome: "C'è già." });
    expect(withoutErrors(errors, ["codice", "nome"])).toEqual({});
    // Niente da togliere: lo stesso oggetto, così la finestra non si ridisegna.
    expect(withoutErrors(errors, ["account"])).toBe(errors);
    const dialog = read("apps/web/atlante/components/duplicate/project-dialog.tsx");
    for (const field of ["codice", "nome", "cliente", "account", "task"]) expect(dialog).toContain(`clear("${field}")`);
  });

  it("i ruoli in una riga, l'Account per primo, e gli altri ruoli", () => {
    const roles = [
      { role: "social_media_manager", name: "Social media manager", people: ["Giulia"] },
      { role: "account", name: "Account", people: ["Davide"] },
      { role: "lead_videomaker", name: "Lead videomaker", people: ["Daniele"] },
      { role: "editor", name: "Editor", people: ["Virginia"] },
      { role: "grafico", name: "Grafico", people: ["Elena"] },
    ];
    expect(rolesSummary(roles, t)).toBe(
      "Account Davide, social media manager Giulia, lead videomaker Daniele, editor Virginia e gli altri ruoli."
    );
    expect(rolesSummary(roles.slice(0, 2), t)).toBe("Account Davide, social media manager Giulia.");
    expect(rolesSummary([{ role: "videomaker", name: "Videomaker", people: ["Marco", "Dario"] }], t)).toBe(
      "Videomaker Marco e Dario."
    );
    expect(rolesSummary([], t)).toBe("Nessuna persona nei ruoli del progetto.");
  });

  it("il codice: maiuscole, solo lettere e numeri, al massimo 12", () => {
    expect(cleanProjectCode("lfbs2")).toBe("LFBS2");
    expect(cleanProjectCode("gm pb-27!")).toBe("GMPB27");
    expect(cleanProjectCode("abcdefghijklmnop")).toBe("ABCDEFGHIJKL");
  });

  it("il menu del progetto c'è nella barra laterale e sulle schede dell'Elenco progetti", () => {
    const sidebar = read("apps/web/components/workspace/sidebar/projects-list-item.tsx");
    expect(sidebar).toContain("duplicateWindows.duplicateProject(project.id)");
    expect(sidebar).toContain("isAuthorized && canCreateProjects");
    const cards = read("apps/web/atlante/components/projects/project-card.tsx");
    expect(cards).toContain("duplicateWindows.duplicateProject(project.id)");
    expect(cards).toContain("canDuplicate &&");
    expect(italian.duplicate.project).toBe("Duplica progetto");
    expect(italian.duplicate.project_created).toBe("Progetto creato");
  });
});

describe("Dopo «Annulla la copia» (segnalazione C del 23 novembre)", () => {
  const base = { removed: ["copia", "copertina"], slug: "zeta3-prova", projectId: "p1" };

  it("la scheda aperta sulla copia tolta si chiude, anche se il menu era stato disegnato prima", () => {
    expect(afterUndo({ ...base, peekId: "copia", pageItem: null, code: "ALBV-95" })).toEqual({
      closeSheet: true,
      goTo: null,
    });
  });

  it("una scheda su un'altra task resta aperta", () => {
    expect(afterUndo({ ...base, peekId: "altra", pageItem: null, code: "ALBV-95" }).closeSheet).toBe(false);
  });

  it("sulla pagina della copia si torna alla bacheca del suo progetto", () => {
    expect(afterUndo({ ...base, peekId: null, pageItem: "albv-95", code: "ALBV-95" }).goTo).toBe(
      "/zeta3-prova/projects/p1/issues/"
    );
    expect(afterUndo({ ...base, peekId: null, pageItem: "ALBV-2", code: "ALBV-95" }).goTo).toBeNull();
  });
});
