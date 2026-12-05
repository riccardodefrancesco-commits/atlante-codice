/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Giro all'indietro del revisore delle regole (9 November 2026), parte B. The new tasks start as Standard
 * (docs/decisioni.md, 27 October: "Le task nuove nascono con l'urgenza Standard"): the window "Nuova task" sends it
 * (packages/constants/src/issue/modal.ts), the quick add of the board and of the lists ("+" in a column) builds its
 * task with createIssuePayload, which starts from Standard too (corrected on 10 November); "Nuova task" in a day of
 * the calendars sends no urgency and the server gives Standard.
 */

import { createIssuePayload } from "../../packages/utils/src/work-item/base";

describe("task nuove: urgenza Standard", () => {
  it("la creazione veloce della bacheca e del calendario parte da Standard", () => {
    const payload = createIssuePayload("progetto-inventato", { name: "Reel gelato al limone" });
    expect(payload.priority).toBe("medium");
  });
});
