/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Giro all'indietro del revisore delle regole (9 November 2026), parte B. The card of a task in Revisione interna
 * says "Visto N di M": N reviewers who looked, of the M reviewers of the task (decision of 27 October, card
 * atlante#39; specifica 13, "Cosa c'è sulla card"; regole_sfera: "Revisione interna ... con Visto N di M"). Since
 * 28 October the executor of Revisione interna is who corrects, no more the reviewers: the card counts the
 * reviewers the server sends (corrected on 10 November). The facts below are the ones the server gives in the Video
 * path (test_percorso_video.py): the editor Serena is the executor, the reviewers Bruno and Marta have both looked.
 */

import { cardLabel } from "@/atlante/card-label";

describe("card in Revisione interna", () => {
  it("dopo che hanno guardato tutti e due i revisori la card dice Visto 2 di 2", () => {
    const label = cardLabel({
      priority: "high",
      closed: false,
      toAssign: false,
      approvalStatus: null,
      approvalConsent: false,
      approvalDue: null,
      roundsUsed: 0,
      roundsIncluded: 2,
      reviewOpen: true,
      seenIds: ["bruno", "marta"],
      reviewerIds: ["bruno", "marta"],
      now: new Date(2026, 10, 9, 10, 0),
    });
    expect(label).toEqual({ kind: "visto", seen: 2, of: 2 });
  });
});
