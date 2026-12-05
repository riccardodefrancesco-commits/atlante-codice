/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Rules reviewer, end of release 0.5 (23 November 2026), part A: delicate rules of the boards that had no test of
 * their own.
 * - The boards by moment (Sfera di cristallo, Bacheca di Il tuo lavoro) are not dragged (docs/decisioni.md, 28
 *   October: "La bacheca è una sola, per momento, e non si trascina"; docs/proposta-chiudere-e-duplicare.md line 23;
 *   design-system/sorgenti/regole_sfera.py). Only the board by phase of the Sfera (pezzo 9) is dragged.
 * - One label on the card, the most urgent first (docs/decisioni.md line 86: Urgente, the client's labels of table
 *   15, Da assegnare, Giro extra, Visto N di M, Giro N di M; line 216: "Scegli editor e urgenza" right after Urgente).
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { cardLabel } from "@/atlante/card-label";
import type { TCardFacts } from "@/atlante/card-label";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const source = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

describe("bacheche per momento: non si trascinano", () => {
  const MOMENT_BOARDS = [
    "apps/web/atlante/components/sfera/board.tsx",
    "apps/web/atlante/components/sfera/your-work-board.tsx",
    "apps/web/atlante/components/sfera/rows.tsx",
    "apps/web/atlante/components/sfera/moments.tsx",
    "apps/web/atlante/components/board/kanban-card.tsx",
  ];

  it.each(MOMENT_BOARDS)("%s non rende trascinabile nessuna card", (path) => {
    const text = source(path);
    expect(text).not.toMatch(/pragmatic-drag-and-drop/);
    expect(text).not.toMatch(/\bdraggable\s*\(/);
    expect(text).not.toMatch(/draggable=\{?\s*true/);
  });

  it("solo la bacheca per fase della Sfera usa il trascinamento", () => {
    expect(source("apps/web/atlante/components/sfera/phase-board.tsx")).toMatch(/\bdraggable\s*\(/);
  });
});

describe("una sola etichetta sulla card: vince la più urgente", () => {
  const NOW = new Date("2026-11-23T09:00:00+01:00");
  const all: TCardFacts = {
    priority: "urgent",
    closed: false,
    toAssign: true,
    approvalStatus: "da_inviare",
    approvalConsent: false,
    approvalDue: null,
    roundsUsed: 3,
    roundsIncluded: 2,
    reviewOpen: true,
    seenIds: ["a"],
    reviewerIds: ["a", "b"],
    chooseRole: "editor",
    now: NOW,
  };

  it("nell'ordine delle decisioni del 27 ottobre e del 16 novembre", () => {
    const order: string[] = [];
    const facts: TCardFacts = { ...all };
    const steps: Partial<TCardFacts>[] = [
      { priority: "medium" },
      { chooseRole: null },
      { approvalStatus: null },
      { toAssign: false },
      { roundsUsed: 1 },
      { reviewOpen: false },
    ];
    order.push(cardLabel(facts)!.kind);
    for (const step of steps) {
      Object.assign(facts, step);
      order.push(cardLabel(facts)?.kind ?? "nessuna");
    }
    expect(order).toEqual(["urgente", "scegli", "pronto", "da_assegnare", "giro_extra", "visto", "giro"]);
  });

  it("nessuna etichetta su una task chiusa", () => {
    expect(cardLabel({ ...all, closed: true })).toBeNull();
  });
});

describe("decisioni del 10 e del 16 novembre senza un test loro", () => {
  it('"Tutte le task" della 0.1: la scelta tra Tabella, Elenco e Bacheca è nascosta, non cancellata (10 novembre)', async () => {
    const { ATLANTE_SHOW_AGENCY_BOARD } = await import("@/atlante/hidden-features");
    expect(ATLANTE_SHOW_AGENCY_BOARD).toBe(false);
    const header = source("apps/web/app/(all)/[workspaceSlug]/(projects)/workspace-views/header.tsx");
    // The choice of the layout is behind the switch, and a layout left on Bacheca or Elenco goes back to the table.
    expect(header).toMatch(/ATLANTE_SHOW_AGENCY_BOARD && \(/);
    expect(header).toMatch(
      /if \(ATLANTE_SHOW_AGENCY_BOARD \|\| !activeLayout \|\| activeLayout === EIssueLayoutTypes\.SPREADSHEET\) return;/
    );
  });

  it('"Chi la vede" nella finestra Nuova vista parte da "Solo io", anche con "Salva come nuova vista" (16 novembre)', () => {
    const page = source("apps/web/atlante/components/sfera/sfera-page.tsx");
    expect(page).toMatch(/mode: "new", name: "", access: "io"/);
    expect(page).toMatch(/mode: "screen", name: "", access: "io"/);
  });
});
