/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The page Notifiche (compito 03, pezzo 5): the groups by day, one row per task and per day, "Rimanda".
 */

import { groupOf, noticeGroups, othersByKind, snoozeDate, unreadOf } from "@/atlante/notices";
import type { TNotice } from "@/atlante/notices";

const SUNDAY = "2026-11-01";

const notice = (
  id: string,
  issue: string,
  day: string,
  kind: TNotice["kind"] = "commento",
  field: string | null = null
) => ({ id, kind, field, issue: { id: issue, name: issue, sequence_id: 1 }, day, read: false }) as TNotice;

describe("Le notifiche per giorno", () => {
  it("Oggi, Ieri, Questa settimana, Prima", () => {
    expect(groupOf("2026-11-01", SUNDAY)).toBe("oggi");
    expect(groupOf("2026-10-31", SUNDAY)).toBe("ieri");
    expect(groupOf("2026-10-27", SUNDAY)).toBe("settimana");
    expect(groupOf("2026-10-25", SUNDAY)).toBe("prima");
  });

  it("una riga per task e per giorno, con gli altri sotto", () => {
    const groups = noticeGroups(
      [
        notice("c3", "piano", SUNDAY),
        notice("c2", "piano", SUNDAY),
        notice("d1", "reel", SUNDAY, "da_guardare"),
        notice("c1", "piano", "2026-10-31"),
      ],
      SUNDAY
    );
    expect(groups.map((block) => block.group)).toEqual(["oggi", "ieri"]);
    const [piano, reel] = groups[0].rows;
    expect([piano.latest.id, piano.others.map((other) => other.id)]).toEqual(["c3", ["c2"]]);
    expect(reel.others).toEqual([]);
    expect(groups[1].rows[0].latest.id).toBe("c1");
  });

  it("e altri N dice cosa c'è dentro, il tipo più frequente prima", () => {
    const others = [
      notice("c1", "gmpv1", SUNDAY),
      notice("d1", "gmpv1", SUNDAY, "consegna_spostata"),
      notice("c2", "gmpv1", SUNDAY),
      notice("c3", "gmpv1", SUNDAY),
    ];
    expect(othersByKind(others)).toEqual([
      { kind: "commento", count: 3 },
      { kind: "consegna_spostata", count: 1 },
    ]);
    // The delivery after the Pubblicazione has its own name (BTMS-4, Rick's test of the pezzo 5).
    const after = notice("p1", "btms4", SUNDAY, "consegna_spostata", "atlante_after_publication");
    expect(othersByKind([after])).toEqual([{ kind: "consegna_dopo", count: 1 }]);
  });

  it("aprire una riga legge tutti i suoi avvisi", () => {
    const [row] = noticeGroups(
      [notice("p2", "btms4", SUNDAY), { ...notice("p1", "btms4", SUNDAY), read: true }, notice("p0", "btms4", SUNDAY)],
      SUNDAY
    )[0].rows;
    expect(unreadOf(row)).toEqual(["p2", "p0"]);
  });

  it("Rimanda: 1 giorno e 3 giorni alla stessa ora; lunedì alle 9 del mattino (Rick, 22 novembre)", () => {
    const friday = new Date(2026, 9, 30, 17, 40);
    expect(snoozeDate("1", friday)).toEqual(new Date(2026, 9, 31, 17, 40));
    expect(snoozeDate("3", friday)).toEqual(new Date(2026, 10, 2, 17, 40));
    expect(snoozeDate("lunedi", friday)).toEqual(new Date(2026, 10, 2, 9, 0));
    expect(snoozeDate("lunedi", new Date(2026, 10, 22, 22, 18))).toEqual(new Date(2026, 10, 23, 9, 0));
    expect(snoozeDate("lunedi", new Date(2026, 10, 2, 9, 0))).toEqual(new Date(2026, 10, 9, 9, 0));
  });
});
