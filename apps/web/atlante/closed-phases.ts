/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** The closed phases of the board (screen 5, approved by Rick on 27 October; docs/specifica/13-design-system.md,
 * "Decisioni del 27 ottobre: fasi chiuse della bacheca"): the phases without tasks and the ones closed by hand
 * become small squares in a bar on the left of the board, in the order of the path. */

export type TPhaseColumn = { id: string; count: number | undefined };

export type TClosedPhasesState = {
  /** Closed by hand: Plane's "comprimi" of the column (collapsedGroups), remembered for every view. */
  collapsed: string[];
  /** The phases empty when the board was loaded: a phase that empties while one works stays a column. */
  emptyAtLoad: ReadonlySet<string>;
  /** Opened in this visit: "Apri nella bacheca", or a card left on a phase closed because empty. */
  opened: ReadonlySet<string>;
};

/** The phases empty when the board loads, once every count is known; undefined while something is loading. */
export function emptyPhases(columns: TPhaseColumn[]): Set<string> | undefined {
  if (columns.some((column) => column.count === undefined)) return undefined;
  return new Set(columns.filter((column) => column.count === 0).map((column) => column.id));
}

/** Is the phase a square in the bar instead of a column? */
export function isClosed(id: string, state: TClosedPhasesState) {
  if (state.collapsed.includes(id)) return true;
  return state.emptyAtLoad.has(id) && !state.opened.has(id);
}

/** Closed by hand stays closed when a card arrives; closed because empty opens again. */
export const closedByHand = (id: string, state: TClosedPhasesState) => state.collapsed.includes(id);

/** The squares of the bar, in the order of the path. */
export const closedPhases = (columns: TPhaseColumn[], state: TClosedPhasesState) =>
  columns.filter((column) => isClosed(column.id, state));

/** The preview is as wide as its header on one line: between 320 and 400 px, beyond that the name shortens. */
export const previewWidth = (header: number) => Math.min(400, Math.max(320, Math.ceil(header)));

/** While dragging, the bar is as wide as the longest "Sposta in <fase>" it can show: between 220 and 320 px, so
 * it does not change from row to row; beyond 320 px the name shortens inside the dashed border. */
export const dragBarWidth = (longestRow: number) => Math.min(320, Math.max(220, Math.ceil(longestRow)));

/** Where the squares are in the bar: 32 px each, one every 40 px, the first 8 px under the top of the bar and 6 px
 * from its left side (in the component: `w-11 px-1.5 py-2 gap-2`, squares `size-8`). */
export const BAR = { top: 8, left: 6, pitch: 40 } as const;

/** The bar widened while a card is dragged: its padding, the height of the line "Lascia la card su una fase chiusa"
 * above the rows, and how far the square of a row is from the top and the left of its row. The rows are one every
 * `BAR.pitch`, without gaps between them: a card is never left "between two phases". */
export const DRAG_PANEL = { padding: 8, hint: 20, squareTop: 4, squareLeft: 4 } as const;

/** Where the widened bar goes, so that every square stays exactly where it is in the bar: the phase under the
 * pointer does not change when the bar widens, for every phase of the bar (prova del 9 novembre, segnalazione A:
 * the rows went down about 45 px and a card left at once on Fatto ended on another phase). The widened bar starts
 * higher than the bar, by its line of text. */
export const dragPanelPlace = (bar: { left: number; top: number }) => ({
  left: bar.left + BAR.left - DRAG_PANEL.padding - DRAG_PANEL.squareLeft,
  top: bar.top + BAR.top - DRAG_PANEL.padding - DRAG_PANEL.hint - DRAG_PANEL.squareTop,
});

/** The times and curves of the new movements (design-system/prototipi/fasi-chiuse-prototipo.html). */
export const MOTION = {
  columnOpen: 220,
  columnClose: 200,
  squareInOut: 160,
  halo: 600,
  barOpen: 180,
  barNames: 60,
  barClose: 160,
  cardSlide: 140,
  cardIn: 160,
  cardBack: 200,
  tooltipDelay: 300,
} as const;

/** The three curves of the new movements: what appears, what goes away, what moves. */
export const CURVES = {
  out: "cubic-bezier(0.2, 0, 0, 1)",
  in: "cubic-bezier(0.4, 0, 1, 1)",
  standard: "cubic-bezier(0.4, 0, 0.2, 1)",
} as const;

/** Who asked the computer for fewer animations sees the changes without movement. */
export const reducedMotion = () =>
  typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
