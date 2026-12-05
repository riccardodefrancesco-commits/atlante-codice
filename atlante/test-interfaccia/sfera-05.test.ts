/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The Sfera di cristallo (compito 03, pezzo 4): the quick filters, the same in every view, and the late tasks.
 */

import { isoDay, shownMonday, toDay } from "@/atlante/calendar";
import { applyQuickFilters, isLate, onlyFollowedOf } from "@/atlante/sfera";
import type { TSferaOptions } from "@/atlante/sfera-options";

const TUESDAY = "2026-10-27";

const task = (id: string, more: Record<string, unknown> = {}) => ({
  id,
  assignee_ids: ["virginia"],
  atlante_client_id: "alfa",
  atlante_work_type: "video",
  project_id: "albv",
  target_date: TUESDAY,
  atlante_moment: "in_lavorazione" as const,
  ...more,
});

const options = (more: Partial<TSferaOptions> = {}) =>
  ({ executor: null, clients: [], workType: null, delivery: "tutte", onlyFollowed: null, ...more }) as TSferaOptions;

describe("I filtri veloci della Sfera", () => {
  const tasks = [
    task("ritardo", { target_date: "2026-10-26" }),
    task("oggi"),
    task("venerdi", { target_date: "2026-10-30", assignee_ids: ["elena"], atlante_work_type: "copertina" }),
    task("prossima", { target_date: "2026-11-03", atlante_client_id: "beta", project_id: "btms" }),
    task("chiusa", { target_date: "2026-10-20", atlante_moment: "fatto" }),
  ];
  const ids = (filters: Partial<TSferaOptions>, more = {}) =>
    applyQuickFilters(tasks, options(filters), { today: TUESDAY, ...more }).map((item) => item.id);

  it("Consegna: in ritardo (non le chiuse), oggi, questa settimana, prossima settimana", () => {
    expect(ids({ delivery: "ritardo" })).toEqual(["ritardo"]);
    expect(ids({ delivery: "oggi" })).toEqual(["oggi"]);
    expect(ids({ delivery: "settimana" })).toEqual(["ritardo", "oggi", "venerdi"]);
    expect(ids({ delivery: "prossima" })).toEqual(["prossima"]);
  });

  it("Persona, Clienti, Tipo di lavoro; nel Calendario Consegna non c'è", () => {
    expect(ids({ executor: "elena" })).toEqual(["venerdi"]);
    expect(ids({ clients: ["beta"] })).toEqual(["prossima"]);
    expect(ids({ workType: "copertina" })).toEqual(["venerdi"]);
    expect(ids({ delivery: "oggi" }, { delivery: false })).toHaveLength(5);
  });

  it("Solo i clienti che segui: acceso all'inizio per chi è project manager, spento per l'amministratore", () => {
    expect(ids({}, { onlyFollowed: true, followed: ["btms"] })).toEqual(["prossima"]);
    expect(onlyFollowedOf(options(), false)).toBe(true);
    expect(onlyFollowedOf(options(), true)).toBe(false);
    expect(onlyFollowedOf(options({ onlyFollowed: false }), false)).toBe(false);
  });

  it('di sabato e domenica "questa settimana" è quella che comincia lunedì, come nella Home', () => {
    const sunday = "2026-11-01";
    const week = [
      task("ven30", { target_date: "2026-10-30" }),
      task("mar3", { target_date: "2026-11-03" }),
      task("lun9", { target_date: "2026-11-09" }),
    ];
    const on = (delivery: TSferaOptions["delivery"]) =>
      applyQuickFilters(week, options({ delivery }), { today: sunday }).map((item) => item.id);
    expect(on("settimana")).toEqual(["mar3"]);
    expect(on("prossima")).toEqual(["lun9"]);
    expect(isoDay(shownMonday(toDay(sunday)))).toBe("2026-11-02");
    expect(isoDay(shownMonday(toDay("2026-10-31")))).toBe("2026-11-02");
    expect(isoDay(shownMonday(toDay(TUESDAY)))).toBe("2026-10-26");
  });

  it("in ritardo: la consegna è passata e la task non è chiusa", () => {
    expect(isLate(task("a", { target_date: "2026-10-26" }), TUESDAY)).toBe(true);
    expect(isLate(task("b", { target_date: "2026-10-26", atlante_moment: "fatto" }), TUESDAY)).toBe(false);
    expect(isLate(task("c", { target_date: null }), TUESDAY)).toBe(false);
  });
});
