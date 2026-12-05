/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Account obbligatorio nel Nuovo progetto (decision of 28 October): who can be the Account.
 */

import { teamMemberIds } from "@/atlante/project-account";

const people: Record<string, { role: number; is_active?: boolean }> = {
  anna: { role: 15, is_active: true },
  admin: { role: 20 },
  fabio: { role: 5, is_active: true },
  sospeso: { role: 15, is_active: false },
};

describe("Account del progetto", () => {
  it("solo le persone del team: niente ospiti, niente chi è sospeso", () => {
    expect(teamMemberIds(["anna", "admin", "fabio", "sospeso", "sconosciuto"], (id) => people[id] ?? null)).toEqual([
      "anna",
      "admin",
    ]);
  });
});
