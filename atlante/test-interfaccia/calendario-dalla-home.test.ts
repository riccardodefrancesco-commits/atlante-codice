/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * #101: from the Home, "Calendario delle uscite" and "Apri il calendario" open the calendar on the day "Oggi" uses,
 * not on the bare today. On Saturday and Sunday that is the Monday after (rule of 1 November), so passing to Week
 * shows the week that starts, and a Saturday at the end of a month opens the month after.
 */

import { readFileSync } from "node:fs";
import { calendarTitle, toDay } from "@/atlante/calendar";
import { sferaCalendar, yourWorkCalendar } from "@/atlante/calendar-options";

const home = readFileSync(new URL("../../apps/web/atlante/components/home/home.tsx", import.meta.url), "utf8");

describe("Il calendario aperto dalla Home (#101)", () => {
  it("domenica 22 novembre, in Settimana: 23-27 novembre, non la settimana appena finita", () => {
    for (const options of [sferaCalendar, yourWorkCalendar]) {
      options.load("persona-101");
      options.goToToday("2026-11-22");
      expect(calendarTitle("settimana", toDay(options.anchor), false)).toBe("23 - 27 novembre 2026");
    }
  });

  it("sabato 31 ottobre, a fine mese: il Mese è novembre", () => {
    sferaCalendar.load("persona-101");
    sferaCalendar.goToToday("2026-10-31");
    expect(calendarTitle("mese", toDay(sferaCalendar.anchor), false)).toBe("Novembre 2026");
    expect(calendarTitle("settimana", toDay(sferaCalendar.anchor), false)).toBe("2 - 6 novembre 2026");
  });

  it("in un giorno lavorativo resta oggi", () => {
    yourWorkCalendar.load("persona-101");
    yourWorkCalendar.goToToday("2026-11-25");
    expect(yourWorkCalendar.anchor).toBe("2026-11-25");
  });

  it("la Home non apre il calendario sul giorno di oggi così com'è", () => {
    expect(home).not.toMatch(/calendarOf\("mese", home\.today\)/);
    expect(home).toMatch(/goToToday\(home\.today\)/);
  });
});

describe("«Oggi» con sabato e domenica accesi (scelta di Rick del 22 novembre)", () => {
  afterEach(() => {
    sferaCalendar.setWeekends(false);
    yourWorkCalendar.setWeekends(false);
  });

  it("domenica 22 novembre: la settimana con il giorno di oggi, 16-22 novembre", () => {
    sferaCalendar.load("persona-b");
    sferaCalendar.setWeekends(true);
    sferaCalendar.goToToday("2026-11-22");
    expect(sferaCalendar.anchor).toBe("2026-11-22");
    expect(calendarTitle("settimana", toDay(sferaCalendar.anchor), true)).toBe("16 - 22 novembre 2026");
  });

  it("sabato 31 ottobre: resta ottobre", () => {
    yourWorkCalendar.load("persona-b");
    yourWorkCalendar.setWeekends(true);
    yourWorkCalendar.goToToday("2026-10-31");
    expect(calendarTitle("mese", toDay(yourWorkCalendar.anchor), true)).toBe("Ottobre 2026");
  });

  it("spenti, resta la regola del 1 novembre: il lunedì dopo", () => {
    sferaCalendar.load("persona-b");
    sferaCalendar.setWeekends(false);
    sferaCalendar.goToToday("2026-11-22");
    expect(sferaCalendar.anchor).toBe("2026-11-23");
  });
});
