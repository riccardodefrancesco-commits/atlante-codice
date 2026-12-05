/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Deleting a task takes its cover away from the board at once, as the server does (riprova of the pezzo 9, giro 2).
 */

import { describe, expect, it } from "vitest";
import { deletedWithTask } from "@/atlante/deleted-children";

describe("copertina della task eliminata", () => {
  const tasks = {
    video: { id: "video", parent_id: null },
    copertina: { id: "copertina", parent_id: "video" },
    sotto: { id: "sotto", parent_id: "copertina" },
    altra: { id: "altra", parent_id: null },
    figlia: { id: "figlia", parent_id: "altra" },
  };

  it("takes away the cover and what is under it", () => {
    expect(deletedWithTask(tasks, "video").toSorted()).toEqual(["copertina", "sotto"]);
  });

  it("leaves the other tasks", () => {
    expect(deletedWithTask(tasks, "altra")).toEqual(["figlia"]);
    expect(deletedWithTask(tasks, "copertina")).toEqual(["sotto"]);
  });

  it("takes nothing away from a task without sub-tasks", () => {
    expect(deletedWithTask(tasks, "sotto")).toEqual([]);
  });
});
