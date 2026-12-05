/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The Revisioni section (screen 10): when it opens by itself, the names, the references.
 */

import {
  blockInProgress,
  initialMode,
  namesList,
  openBlockIds,
  referenceText,
  stillToLook,
  toDo,
} from "@/atlante/reviews";
import type { TAtlanteClientBlock, TAtlanteCorrection, TAtlanteInternalBlock, TAtlanteReviews } from "@/atlante/types";

const row = (id: string, done = false): TAtlanteCorrection => ({
  id,
  text: `Correzione ${id}`,
  reference: "",
  attachment: null,
  author: null,
  created_at: "2026-10-27T09:00:00Z",
  done_at: done ? "2026-10-27T10:00:00Z" : null,
  done_by: null,
});

const internal = (id: string, open: boolean, seen: (string | null)[], corrections: TAtlanteCorrection[] = []) =>
  ({
    kind: "interna",
    id,
    round: 2,
    date: "2026-10-27",
    moment: "2026-10-27T08:00:00Z",
    open,
    current: open,
    reviewers: seen.map((seenAt, index) => ({
      id: `r${index}`,
      name: ["Giulia", "Rick"][index],
      seen_at: seenAt,
      corrections: 0,
    })),
    seen: seen.filter(Boolean).length,
    all_seen_at: null,
    fixers: [{ id: "v", name: "Virginia" }],
    corrections,
  }) satisfies TAtlanteInternalBlock;

const client = (id: string, current: boolean, corrections: TAtlanteCorrection[]) =>
  ({
    kind: "cliente",
    id,
    round: 1,
    date: "2026-10-23",
    moment: "2026-10-23T08:00:00Z",
    recorded_by: "Alessandra",
    note: "La musica è troppo alta.",
    counts: true,
    change: "giro di revisione, file _2",
    new_round: 2,
    extra: false,
    current,
    latest: true,
    corrections,
  }) satisfies TAtlanteClientBlock;

const section = (...blocks: TAtlanteReviews["blocks"]): TAtlanteReviews => ({
  work_type: "video",
  reference: "minuto",
  round: 2,
  included: 2,
  extra: false,
  blocks,
  me: { id: "r1", can_mark_seen: true, can_change_type: false },
  changes_fixers: [],
});

describe("sezione Revisioni", () => {
  it("mezza aperta da sola quando c'è un giro in corso", () => {
    const reviews = section(
      internal("b3", true, ["2026-10-27T10:14:00Z", null]),
      client("b2", false, [row("a", true)])
    );
    expect(initialMode(reviews)).toBe("mezza");
    expect(blockInProgress(reviews)?.id).toBe("b3");
  });

  it("le modifiche del cliente sono in corso finché resta una correzione da fare", () => {
    expect(initialMode(section(client("b2", true, [row("a"), row("b", true)])))).toBe("mezza");
    expect(initialMode(section(client("b2", true, [row("a", true)])))).toBe("chiusa");
    expect(initialMode(section(internal("b1", false, ["x", "y"])))).toBe("chiusa");
  });

  it("aperta: il giro in corso e quello prima, i più vecchi piegati", () => {
    const reviews = section(
      internal("b3", true, [null, null]),
      client("b2", false, [row("a", true)]),
      internal("b1", false, ["x", "y"])
    );
    expect([...openBlockIds(reviews)]).toEqual(["b3", "b2"]);
  });

  it("chi manca, le correzioni da fare", () => {
    const block = internal("b3", true, ["2026-10-27T10:14:00Z", null], [row("a"), row("b", true)]);
    expect(stillToLook(block).map((person) => person.name)).toEqual(["Rick"]);
    expect(toDo(block.corrections)).toBe(1);
  });

  it("nomi in italiano", () => {
    expect(namesList(["Rick"])).toBe("Rick");
    expect(namesList(["Giulia", "Rick"])).toBe("Giulia e Rick");
    expect(namesList(["Giulia", "Rick", "Virginia"])).toBe("Giulia, Rick e Virginia");
  });

  it("il riferimento come si vede nella correzione", () => {
    expect(referenceText("slide", "3")).toBe("Slide 3");
    expect(referenceText("slide", "Slide 4")).toBe("Slide 4");
    expect(referenceText("minuto", " 0:12 ")).toBe("0:12");
    expect(referenceText("pagina", "Contatti")).toBe("Contatti");
  });
});
