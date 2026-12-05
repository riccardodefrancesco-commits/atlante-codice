/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The closed phases of the board (screen 5, rules of 27 October): which phases are squares in the bar, and the
 * widths of the preview and of the widened bar.
 */

import {
  BAR,
  DRAG_PANEL,
  closedByHand,
  closedPhases,
  dragBarWidth,
  dragPanelPlace,
  emptyPhases,
  isClosed,
  previewWidth,
} from "@/atlante/closed-phases";

const columns = [
  { id: "script", count: 2 },
  { id: "approvazione_script", count: 0 },
  { id: "girato", count: 0 },
  { id: "montaggio", count: 3 },
  { id: "fatto", count: 14 },
];

describe("fasi chiuse della bacheca", () => {
  it("le fasi vuote al caricamento, quando tutti i numeri sono arrivati", () => {
    expect(emptyPhases(columns)).toEqual(new Set(["approvazione_script", "girato"]));
    expect(emptyPhases([...columns, { id: "nuova", count: undefined }])).toBeUndefined();
  });

  it("vuote e chiuse a mano diventano quadratini, nell'ordine del percorso", () => {
    const state = {
      collapsed: ["fatto"],
      emptyAtLoad: new Set(["approvazione_script", "girato"]),
      opened: new Set<string>(),
    };
    expect(closedPhases(columns, state).map((column) => column.id)).toEqual(["approvazione_script", "girato", "fatto"]);
    expect(closedByHand("fatto", state)).toBe(true);
    expect(closedByHand("girato", state)).toBe(false);
  });

  it("una fase aperta in questa visita resta colonna, anche se era vuota", () => {
    const state = { collapsed: [], emptyAtLoad: new Set(["girato"]), opened: new Set(["girato"]) };
    expect(isClosed("girato", state)).toBe(false);
  });

  it("una fase che si svuota mentre si lavora resta colonna fino al prossimo caricamento", () => {
    const state = { collapsed: [], emptyAtLoad: new Set(["girato"]), opened: new Set<string>() };
    expect(isClosed("montaggio", state)).toBe(false); // ora vuota, ma al caricamento aveva task
  });

  it("chiusa a mano vince anche se aperta prima", () => {
    const state = { collapsed: ["girato"], emptyAtLoad: new Set<string>(), opened: new Set(["girato"]) };
    expect(isClosed("girato", state)).toBe(true);
  });

  it("anteprima tra 320 e 400 px, barra allargata tra 220 e 320 px", () => {
    expect(previewWidth(250)).toBe(320);
    expect(previewWidth(380.2)).toBe(381);
    expect(previewWidth(520)).toBe(400);
    expect(dragBarWidth(180)).toBe(220);
    expect(dragBarWidth(252.4)).toBe(253);
    expect(dragBarWidth(400)).toBe(320);
  });

  it("quando la barra si allarga ogni fase resta sotto il puntatore", () => {
    // Prova del 9 novembre, segnalazione A: le righe scendevano di circa 45 px e una card lasciata subito sul
    // quadratino di Fatto finiva su un'altra fase. Il quadratino di ogni riga resta dov'era nella barra.
    const bar = { left: 24, top: 180 };
    const panel = dragPanelPlace(bar);
    for (let index = 0; index < 8; index++) {
      const squareInBar = { left: bar.left + BAR.left, top: bar.top + BAR.top + index * BAR.pitch };
      const squareInRow = {
        left: panel.left + DRAG_PANEL.padding + DRAG_PANEL.squareLeft,
        top: panel.top + DRAG_PANEL.padding + DRAG_PANEL.hint + index * BAR.pitch + DRAG_PANEL.squareTop,
      };
      expect(squareInRow).toEqual(squareInBar);
    }
    // Le righe sono una sotto l'altra senza spazi: il centro di ogni quadratino cade nella sua riga.
    const rowsTop = panel.top + DRAG_PANEL.padding + DRAG_PANEL.hint;
    const fifthSquareCenter = bar.top + BAR.top + 4 * BAR.pitch + 16;
    expect(Math.floor((fifthSquareCenter - rowsTop) / BAR.pitch)).toBe(4);
  });
});
