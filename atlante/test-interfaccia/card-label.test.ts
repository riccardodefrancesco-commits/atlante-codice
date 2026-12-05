/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The new board card (screen 5): one row of labels, the most urgent wins.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { cardLabel } from "@/atlante/card-label";
import type { TCardFacts } from "@/atlante/card-label";

const now = new Date(2026, 9, 27, 10, 0); // 27 ottobre
const facts = (more: Partial<TCardFacts> = {}): TCardFacts => ({
  priority: "medium",
  closed: false,
  toAssign: false,
  approvalStatus: null,
  approvalConsent: false,
  approvalDue: null,
  roundsUsed: 0,
  roundsIncluded: 2,
  reviewOpen: false,
  seenIds: [],
  reviewerIds: ["giulia", "rick"],
  now,
  ...more,
});

describe("etichette della card", () => {
  it("niente etichetta quando non serve", () => {
    expect(cardLabel(facts())).toBeNull();
    expect(cardLabel(facts({ priority: "urgent", closed: true }))).toBeNull();
  });

  it("Urgente vince su tutto", () => {
    expect(cardLabel(facts({ priority: "urgent", toAssign: true, approvalStatus: "da_inviare" }))).toEqual({
      kind: "urgente",
    });
  });

  it("poi le etichette del cliente della tavola 15", () => {
    expect(cardLabel(facts({ approvalStatus: "da_inviare", toAssign: true }))).toEqual({ kind: "pronto" });
    expect(cardLabel(facts({ approvalStatus: "attesa", approvalDue: "2026-11-05" }))).toEqual({
      kind: "attesa",
      days: 9,
    });
    // Dal sedicesimo giorno: silenzio-assenso da confermare; con il sì esplicito resta in attesa, tempo finito.
    expect(cardLabel(facts({ approvalStatus: "attesa", approvalDue: "2026-10-26" }))).toEqual({ kind: "silenzio" });
    expect(cardLabel(facts({ approvalStatus: "attesa", approvalDue: "2026-10-26", approvalConsent: true }))).toEqual({
      kind: "attesa",
      days: -1,
    });
  });

  it("poi Da assegnare, il giro extra, il Visto e il giro", () => {
    expect(cardLabel(facts({ toAssign: true, roundsUsed: 3 }))).toEqual({ kind: "da_assegnare" });
    expect(cardLabel(facts({ roundsUsed: 3, reviewOpen: true }))).toEqual({ kind: "giro_extra", number: 1 });
    expect(cardLabel(facts({ reviewOpen: true, seenIds: ["giulia"], roundsUsed: 1 }))).toEqual({
      kind: "visto",
      seen: 1,
      of: 2,
    });
    expect(cardLabel(facts({ reviewOpen: true, seenIds: ["giulia", "rick", "altro"] }))).toEqual({
      kind: "visto",
      seen: 2,
      of: 2,
    });
    expect(cardLabel(facts({ roundsUsed: 1 }))).toEqual({ kind: "giro", round: 1, included: 2 });
  });

  it("con 2 giri inclusi la terza richiesta di modifiche è la prima a pagamento", () => {
    // Scelta di Rick del 10 novembre: un giro è una richiesta di modifiche del cliente.
    expect(cardLabel(facts({ roundsUsed: 0 }))).toBeNull();
    expect(cardLabel(facts({ roundsUsed: 1 }))).toEqual({ kind: "giro", round: 1, included: 2 });
    expect(cardLabel(facts({ roundsUsed: 2 }))).toEqual({ kind: "giro", round: 2, included: 2 });
    expect(cardLabel(facts({ roundsUsed: 3 }))).toEqual({ kind: "giro_extra", number: 1 });
    expect(cardLabel(facts({ roundsUsed: 1, roundsIncluded: 0 }))).toEqual({ kind: "giro_extra", number: 1 });
  });

  it("i giri a pagamento si numerano: Giro extra 1, Giro extra 2 (Rick, 11 novembre)", () => {
    expect(cardLabel(facts({ roundsUsed: 4 }))).toEqual({ kind: "giro_extra", number: 2 });
    expect(cardLabel(facts({ roundsUsed: 5, roundsIncluded: 1 }))).toEqual({ kind: "giro_extra", number: 4 });
    const root = fileURLToPath(new URL("../../", import.meta.url));
    const { atlante } = JSON.parse(readFileSync(`${root}packages/i18n/src/locales/it/atlante.json`, "utf8"));
    // Lo stesso numero dappertutto: card, pastiglia e blocchi della sezione Revisioni, riquadro dell'approvazione.
    expect(atlante.card.round_extra).toBe("Giro extra {number}");
    expect(atlante.reviews.pill_extra).toBe("Giro extra {number}");
    expect(atlante.reviews.round_extra).toBe("giro extra {number}");
    expect(atlante.reviews.badge_extra).toBe("Giro extra {number}, a pagamento");
    expect(atlante.reviews.change_extra).toBe("Giro extra {number}, a pagamento");
    expect(atlante.approval.badge_extra).toBe("Giro extra {number}");
    expect(atlante.approval.changes_extra).toContain("Comincia il giro extra {number}, a pagamento");
    expect(atlante.approval.kind_round_extra).toContain("Giro extra {number}, a pagamento");
    const card = readFileSync(`${root}apps/web/atlante/components/board/kanban-card.tsx`, "utf8");
    expect(card).toContain('t("atlante.card.round_extra", { number: label.number })');
  });

  it("il Visto conta i revisori della task, non chi corregge", () => {
    // In Revisione interna l'esecutore è chi corregge: non è tra quelli che devono guardare.
    expect(
      cardLabel(facts({ reviewOpen: true, reviewerIds: ["bruno", "marta"], seenIds: ["bruno", "marta"] }))
    ).toEqual({ kind: "visto", seen: 2, of: 2 });
    expect(cardLabel(facts({ reviewOpen: true, reviewerIds: ["bruno", "marta"], seenIds: [] }))).toEqual({
      kind: "visto",
      seen: 0,
      of: 2,
    });
    // Senza revisori da guardare non c'è niente da contare.
    expect(cardLabel(facts({ reviewOpen: true, reviewerIds: [] }))).toBeNull();
  });

  it("senza giri nel contratto valgono i due di sempre", () => {
    expect(cardLabel(facts({ roundsUsed: 2, roundsIncluded: null }))).toEqual({ kind: "giro", round: 2, included: 2 });
    expect(cardLabel(facts({ roundsUsed: 3, roundsIncluded: null }))).toEqual({ kind: "giro_extra", number: 1 });
  });
});
