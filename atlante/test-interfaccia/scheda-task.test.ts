/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The sheet of a task (screen 9): which sections open by themselves, the person's choice remembered until
 * something newer arrives, and the small texts of the summaries.
 */

import {
  automaticMode,
  descriptionLines,
  hasText,
  historyLine,
  plainText,
  relativeDay,
  sectionMode,
  SHEET_SECTIONS,
} from "@/atlante/task-sheet";
import type { TSheetFacts } from "@/atlante/task-sheet";

const facts = (more: Partial<TSheetFacts> = {}): TSheetFacts => ({
  hasDescription: false,
  roundInProgress: false,
  mention: null,
  roundSince: null,
  mySubTask: false,
  ...more,
});

describe("sezioni della scheda", () => {
  it("sempre nello stesso ordine, Canali arriva con la 0.6", () => {
    expect(SHEET_SECTIONS).toEqual([
      "descrizione",
      "revisioni",
      "commenti",
      "file",
      "sotto_task",
      "dettagli",
      "storico",
    ]);
  });

  it("si aprono da sole solo quando dentro c'è qualcosa per te", () => {
    expect(SHEET_SECTIONS.map((key) => automaticMode(key, facts()))).toEqual(Array(7).fill("chiusa"));
    const busy = facts({
      hasDescription: true,
      roundInProgress: true,
      mention: { comment_id: "c1", at: "2026-10-28T09:00:00Z" },
      mySubTask: true,
    });
    expect(automaticMode("descrizione", busy)).toBe("mezza");
    expect(automaticMode("revisioni", busy)).toBe("mezza");
    expect(automaticMode("commenti", busy)).toBe("mezza");
    expect(automaticMode("sotto_task", busy)).toBe("aperta");
    expect(automaticMode("file", busy)).toBe("chiusa");
    expect(automaticMode("dettagli", busy)).toBe("chiusa");
    expect(automaticMode("storico", busy)).toBe("chiusa");
  });

  it("la scelta della persona vince, finché non arriva qualcosa di più nuovo", () => {
    const closed = { descrizione: { mode: "chiusa" as const, at: "2026-10-28T10:00:00Z" } };
    expect(sectionMode("descrizione", closed, facts({ hasDescription: true }))).toBe("chiusa");
    expect(sectionMode("descrizione", {}, facts({ hasDescription: true }))).toBe("mezza");

    const comments = { commenti: { mode: "chiusa" as const, at: "2026-10-28T10:00:00Z" } };
    const older = facts({ mention: { comment_id: "c1", at: "2026-10-28T09:00:00Z" } });
    const newer = facts({ mention: { comment_id: "c2", at: "2026-10-28T11:00:00Z" } });
    expect(sectionMode("commenti", comments, older)).toBe("chiusa");
    expect(sectionMode("commenti", comments, newer)).toBe("mezza");

    const reviews = { revisioni: { mode: "chiusa" as const, at: "2026-10-27T10:00:00Z" } };
    const round = facts({ roundInProgress: true, roundSince: "2026-10-28T08:00:00Z" });
    expect(sectionMode("revisioni", reviews, round)).toBe("mezza");
    expect(sectionMode("dettagli", { dettagli: { mode: "aperta", at: "2026-10-28T10:00:00Z" } }, facts())).toBe(
      "aperta"
    );
  });
});

describe("testi della scheda", () => {
  it("conta le righe della descrizione e riconosce quella vuota", () => {
    expect(descriptionLines("<p>Uno</p><p>Due</p><ul><li>Tre</li></ul><p></p>")).toBe(3);
    expect(descriptionLines("<p>Uno<br>Due</p>")).toBe(2);
    expect(hasText("<p></p><p>&nbsp;</p>")).toBe(false);
    expect(hasText("<p>Reel di 30 secondi</p>")).toBe(true);
    expect(plainText("<p>Reel di 30 secondi</p><p>Musica &amp; sottotitoli</p>")).toBe(
      "Reel di 30 secondi\nMusica & sottotitoli"
    );
  });

  it("oggi, ieri o il giorno", () => {
    const now = new Date(2026, 9, 28, 12, 0);
    expect(relativeDay(new Date(2026, 9, 28, 10, 20).toISOString(), now)).toMatchObject({
      kind: "oggi",
      time: "10:20",
    });
    expect(relativeDay(new Date(2026, 9, 27, 17, 40).toISOString(), now)).toMatchObject({
      kind: "ieri",
      time: "17:40",
    });
    expect(relativeDay(new Date(2026, 9, 14, 9, 0).toISOString(), now)).toMatchObject({ kind: "data", date: "14 ott" });
  });
});

// A translation that gives back the key: the test reads which sentence was chosen.
const t = (key: string, params?: Record<string, string>) => (params ? `${key} ${JSON.stringify(params)}` : key);

describe("riassunto dello Storico", () => {
  it("cita le righe di Atlante, già in italiano", () => {
    const line = {
      field: "atlante_phase",
      new_value: "Revisione interna",
      comment: "La task è entrata in Revisione interna. Esecutore: Elena.",
    };
    expect(historyLine(t, line)).toBe("La task è entrata in Revisione interna");
  });

  it("non cita mai le frasi inglesi di Plane", () => {
    expect(historyLine(t, { field: "description", new_value: "", comment: "updated the description to" })).toBe(
      "atlante.sheet.history_description"
    );
    expect(historyLine(t, { field: "atlante_client", new_value: "Alfa", comment: "updated the client to" })).toBe(
      "atlante.sheet.history_client"
    );
    expect(historyLine(t, { field: "labels", new_value: "Urgente", comment: "added label" })).toBe(
      "atlante.sheet.history_change"
    );
  });
});
