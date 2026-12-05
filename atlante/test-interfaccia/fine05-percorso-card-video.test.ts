/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Revisore delle regole, giro di fine 0.5 (23 November 2026), parte B. The one label of the card of a reel along
 * the whole path of apps/api/plane/atlante/tests/test_fine05_percorso_video_intero.py (a client with one round in
 * the contract), with the facts the server sends at each step. Rules: docs/decisioni.md, 27 October (one label, the
 * most urgent wins: Urgente, the client's labels, Da assegnare, Giro extra, Visto N di M, Giro N di M), 28 October
 * (Visto counts the reviewers), 10 November (a round is a request of the client), 11 November ("Giro extra 1",
 * "Giro extra 2"), 16 November (choice 1 of pezzo 9: "Scegli editor e urgenza" right after Urgente).
 */

import { cardLabel, type TCardFacts } from "@/atlante/card-label";

const base: TCardFacts = {
  priority: "medium",
  closed: false,
  toAssign: false,
  approvalStatus: null,
  approvalConsent: false,
  approvalDue: null,
  roundsUsed: 0,
  roundsIncluded: 1,
  reviewOpen: false,
  seenIds: [],
  reviewerIds: [],
  chooseRole: null,
  now: new Date(2026, 10, 4, 10, 0),
};

const at = (facts: Partial<TCardFacts>) => cardLabel({ ...base, ...facts });

describe("la card di un reel dal modello a Fatto", () => {
  it("Script: nessuna etichetta", () => {
    expect(at({})).toBeNull();
  });
  it("Approvazione script: pronto da inviare, poi i giorni del cliente", () => {
    expect(at({ approvalStatus: "da_inviare" })).toEqual({ kind: "pronto" });
    expect(at({ approvalStatus: "attesa", approvalDue: "2026-11-19" })).toEqual({ kind: "attesa", days: 15 });
  });
  it("Girato senza editor: Scegli editor e urgenza; Urgente viene prima", () => {
    expect(at({ chooseRole: "editor" })).toEqual({ kind: "scegli", role: "editor" });
    expect(at({ chooseRole: "editor", priority: "urgent" })).toEqual({ kind: "urgente" });
  });
  it("Revisione interna della prima versione: Visto 0 di 1, poi 1 di 1", () => {
    expect(at({ reviewOpen: true, reviewerIds: ["remo"], seenIds: [] })).toEqual({ kind: "visto", seen: 0, of: 1 });
    expect(at({ reviewOpen: true, reviewerIds: ["remo"], seenIds: ["remo"] })).toEqual({
      kind: "visto",
      seen: 1,
      of: 1,
    });
  });
  it("prima richiesta del cliente: Giro 1 di 1", () => {
    expect(at({ roundsUsed: 1 })).toEqual({ kind: "giro", round: 1, included: 1 });
  });
  it("seconda e terza richiesta: Giro extra 1 e Giro extra 2, anche in Revisione interna", () => {
    expect(at({ roundsUsed: 2 })).toEqual({ kind: "giro_extra", number: 1 });
    expect(at({ roundsUsed: 3, reviewOpen: true, reviewerIds: ["remo"] })).toEqual({ kind: "giro_extra", number: 2 });
  });
  it("dopo i 15 giorni: silenzio-assenso da confermare, ma non per un lavoro che vuole il sì", () => {
    const late = { approvalStatus: "attesa", approvalDue: "2026-12-10", now: new Date(2026, 11, 11, 9, 0) };
    expect(at({ ...late, roundsUsed: 2 })).toEqual({ kind: "silenzio" });
    expect(at({ ...late, approvalConsent: true })).toEqual({ kind: "attesa", days: -1 });
  });
  it("Fatto: nessuna etichetta", () => {
    expect(at({ closed: true, priority: "urgent", roundsUsed: 3 })).toBeNull();
  });
});
