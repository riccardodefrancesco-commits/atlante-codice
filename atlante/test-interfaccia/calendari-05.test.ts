/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The calendars (compito 03, pezzo 3): the days of a month and of a week, the title and the rows of a day.
 */

import {
  byDay,
  calendarRange,
  calendarTitle,
  calendarWeeks,
  dayNumber,
  isoDay,
  monthBlocks,
  shiftAnchor,
  toDay,
} from "@/atlante/calendar";

const TUESDAY = toDay("2026-10-27");

describe("I giorni del calendario", () => {
  it("il mese di ottobre 2026: cinque settimane da lunedì 28 settembre, senza sabato e domenica", () => {
    const weeks = calendarWeeks("mese", TUESDAY, false);
    expect(weeks).toHaveLength(5);
    expect(weeks.map((week) => week.length)).toEqual([5, 5, 5, 5, 5]);
    expect(isoDay(weeks[0][0])).toBe("2026-09-28");
    expect(isoDay(weeks[4][4])).toBe("2026-10-30");
  });

  it("con sabato e domenica sette giorni per settimana; al server si chiedono sempre tutti", () => {
    expect(calendarWeeks("mese", TUESDAY, true)[0]).toHaveLength(7);
    expect(calendarRange("mese", TUESDAY)).toEqual(["2026-09-28", "2026-11-01"]);
    expect(calendarRange("settimana", TUESDAY)).toEqual(["2026-10-26", "2026-11-01"]);
  });

  it("il titolo: il mese, la settimana, la settimana a cavallo di due mesi", () => {
    expect(calendarTitle("mese", TUESDAY, false)).toBe("Ottobre 2026");
    expect(calendarTitle("settimana", TUESDAY, false)).toBe("26 - 30 ottobre 2026");
    expect(calendarTitle("settimana", toDay("2026-10-01"), false)).toBe("28 settembre - 2 ottobre 2026");
  });

  it("avanti e indietro di un mese o di una settimana", () => {
    expect(isoDay(shiftAnchor("mese", TUESDAY, 1))).toBe("2026-11-01");
    expect(isoDay(shiftAnchor("mese", toDay("2026-01-31"), -1))).toBe("2025-12-01");
    expect(isoDay(shiftAnchor("settimana", TUESDAY, 1))).toBe("2026-11-02");
  });

  it("il primo del mese scrive anche il mese", () => {
    expect(dayNumber(toDay("2026-10-01"))).toBe("1 ott");
    expect(dayNumber(TUESDAY)).toBe("27");
  });
});

describe("Le righe di un giorno", () => {
  it("al massimo tre: con quattro, due e «+ 2 altre»", () => {
    expect(monthBlocks([1, 2, 3])).toEqual({ shown: [1, 2, 3], more: 0 });
    expect(monthBlocks([1, 2, 3, 4])).toEqual({ shown: [1, 2], more: 2 });
  });

  it("raggruppate per giorno nell'ordine del server", () => {
    const days = byDay([
      { day: "2026-10-27", title: "A" },
      { day: "2026-10-28", title: "B" },
      { day: "2026-10-27", title: "C" },
    ]);
    expect(days.get("2026-10-27")?.map((entry) => entry.title)).toEqual(["A", "C"]);
  });
});
