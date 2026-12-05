/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** Closing a task in Fatto (compito 03, pezzo 7; docs/proposta-chiudere-e-duplicare.md, approved by Rick on 29
 * October 2026). Every way of closing ends here: the card left on Fatto in the bar or in its open column, "Passa a
 * Fatto" in the sheet, "ho finito" at the last phase.
 *
 * 1. Just before the task moves, Atlante asks the server what the notice will say (phases skipped, corrections
 *    without a tick, sub-tasks to do) and whether Faust celebrates.
 * 2. The task moves, as every card does, and the closing is saved.
 * 3. Then Plane's notice, 5 seconds: "ALFV-9 è fatta" with the title and Annulla, green when everything is in
 *    order, yellow with what is missing. Faust runs only now, when the closing is already saved.
 *
 * The channels of the task arrive with the 0.6: the last tick of the channels that closes the task by itself will
 * call `showClosingNotice` too, for who put the tick (docs/proposta-canali.md). */

import { toastManager } from "@plane/blocks/toast";
import { atlantePhasesService } from "@/atlante/hooks/use-phases";
import { prefersLessMotion, runFaust } from "@/atlante/faust";
import { atlanteT } from "@/atlante/text";
import type { TAtlanteClosing } from "@/atlante/types";

/** The movements of the closing (docs/proposta-chiudere-e-duplicare.md, "Tempi"), in milliseconds. */
export const CLOSING = {
  /** The tick on the card, with a small bounce. */
  tick: 240,
  /** The time to see it. */
  pause: 80,
  /** The card flies into the square of Fatto. */
  fly: 200,
  /** The square of Fatto stays green. */
  squareGreen: 600,
  /** Fatto open as a column: the green halo of the card. */
  halo: 900,
  /** Plane's notice. */
  notice: 5000,
} as const;

/** The notice comes when the card is in Fatto: after the tick, the pause and the flight. */
export const NOTICE_AFTER_FLIGHT = CLOSING.tick + CLOSING.pause + CLOSING.fly;

type TTranslate = (key: string, params?: Record<string, unknown>) => string;

/** True when a move goes into Fatto (Plane's group "completed") from a phase that is not. */
export const closesTask = (fromGroup: string | undefined, toGroup: string | undefined) =>
  toGroup === "completed" && fromGroup !== "completed";

/** Under the title of the notice: the task's title when everything is in order; otherwise what is missing, and
 * that the history writes it. */
export function closingDescription(closing: TAtlanteClosing | null, name: string, historySays: string): string {
  if (!closing || closing.in_order) return closing?.name ?? name;
  const missing = [closing.skipped_text, closing.open_text].filter(Boolean).join(" ");
  return missing ? `${missing} ${historySays}` : closing.name;
}

/** Saves started by Plane's board for a card (use-group-dragndrop.ts): the closing waits for its own. */
const saves = new Map<string, Promise<unknown>>();

export function rememberSave(issueId: string, save: Promise<unknown>) {
  saves.set(issueId, save);
  void save
    .finally(() => {
      if (saves.get(issueId) === save) saves.delete(issueId);
    })
    .catch(() => undefined);
}

/** True when the last save of the card went well (or there was none to wait for). */
export async function saved(issueId: string): Promise<boolean> {
  const save = saves.get(issueId);
  if (!save) return true;
  try {
    await save;
    return true;
  } catch {
    return false;
  }
}

const wait = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, Math.max(0, ms)));

/** What the notice will say, asked just before the move; null if the server does not answer in time: then the
 * notice is the plain green one, without Faust. */
export async function askClosing(
  workspaceSlug: string,
  projectId: string,
  issueId: string,
  fromStateId: string,
  toStateId: string
): Promise<TAtlanteClosing | null> {
  const late = new Promise<null>((resolve) => window.setTimeout(() => resolve(null), 2500));
  const answer = atlantePhasesService
    .closing(workspaceSlug, projectId, issueId, fromStateId, toStateId)
    .catch(() => null);
  return Promise.race([answer, late]);
}

let stopFaust: (() => void) | null = null;

/** Plane's notice of a closing, 5 seconds, with Annulla. With Faust, Faust still in the notice instead of the tick
 * and the big Faust running along the bottom of the screen (not with "less motion": only the still one). */
export function showClosingNotice({
  closing,
  code,
  name,
  onUndo,
  t,
}: {
  closing: TAtlanteClosing | null;
  code: string;
  name: string;
  onUndo: () => void;
  t: TTranslate;
}) {
  const missing = !!closing && !closing.in_order;
  const faust = !!closing?.faust && !missing;
  stopFaust?.();
  stopFaust = null;
  const id = toastManager.add({
    title: t("atlante.closing.done", { code: closing?.code ?? code }),
    description: closingDescription(closing, name, t("atlante.closing.history_says")),
    timeout: CLOSING.notice,
    // Base UI writes it on the notice (data-type): atlante.css draws Faust still instead of the tick.
    ...(faust ? { type: "atlante-faust" } : {}),
    data: {
      variant: missing ? "warning" : "success",
      actions: [
        {
          label: t("atlante.closed_phases.undo"),
          onClick: () => {
            stopFaust?.();
            stopFaust = null;
            toastManager.close(id);
            onUndo();
          },
        },
      ],
    },
  });
  if (faust && !prefersLessMotion())
    // The notice is drawn at the next frames: Faust stops before it and passes behind it.
    window.requestAnimationFrame(() =>
      window.requestAnimationFrame(() => {
        // The notice itself (its title and its X carry the same mark).
        const notices = document.querySelectorAll<HTMLElement>('[role="dialog"][data-type="atlante-faust"]');
        stopFaust = runFaust(notices[notices.length - 1] ?? null, { phone: window.innerWidth < 768 });
      })
    );
}

/** Closings that a piece of Atlante already takes care of, with its own tick and its own notice: the card left on
 * Fatto, in the bar or in its open column. */
const ownClosings = new Set<string>();

type TClosingRoot = {
  state: { getStateById: (stateId: string | null | undefined) => { group?: string } | undefined };
  projectRoot?: { project?: { getProjectIdentifierById?: (projectId: string | null | undefined) => string } };
};
type TUpdatedTask = {
  id: string;
  name: string;
  state_id?: string | null;
  sort_order?: number | null;
  sequence_id?: number;
};
type TClosingUndo = (back: { state_id: string; sort_order?: number }) => Promise<unknown> | void;

/** Every other way of closing a task (Rick, 15 November 2026): the menu Fase of the sheet, the field Fase of the
 * Elenco, of the Tabella and of every other view, any menu that changes the phase. They all save through Plane's
 * one update of a task (issueUpdate in base-issues.store.ts), which asks here: when the update takes the task into
 * Fatto from a phase that is not, this returns what to do once it is saved, the same notice as every closing
 * (green, or yellow with what is missing), with Annulla and, with the same rules, Faust. Null for every other
 * update, and for the closings a piece of Atlante already takes care of.
 * More tasks closed together: Plane's update of many tasks is not in Atlante's interface today and does not pass
 * here; when it arrives it gets one notice for all of them (docs/decisioni.md, 15 November, to confirm). */
export function closingOfUpdate(
  root: TClosingRoot,
  workspaceSlug: string,
  projectId: string,
  before: TUpdatedTask | undefined,
  data: { state_id?: string | null },
  {
    ask = askClosing,
    show = showClosingNotice,
    t = atlanteT,
  }: { ask?: typeof askClosing; show?: typeof showClosingNotice; t?: TTranslate } = {}
): ((undo: TClosingUndo) => Promise<void>) | null {
  const from = before?.state_id;
  const to = data.state_id;
  if (!before || !from || !to || from === to || ownClosings.has(before.id)) return null;
  if (!closesTask(root.state.getStateById(from)?.group, root.state.getStateById(to)?.group)) return null;
  // Asked while the move is saved, as for a card left on Fatto: the notice never makes the saving wait.
  const asked = ask(workspaceSlug, projectId, before.id, from, to);
  const identifier = root.projectRoot?.project?.getProjectIdentifierById?.(projectId) ?? "";
  return async (undo) => {
    const closing = await asked;
    show({
      closing,
      code: `${identifier}-${before.sequence_id ?? ""}`,
      name: before.name,
      // Annulla: back to its phase and to its place in it. The server puts it back exactly as it was.
      onUndo: () =>
        void undo({ state_id: from, ...(before.sort_order == null ? {} : { sort_order: before.sort_order }) }),
      t,
    });
  };
}

/** The whole closing, for a move made by Plane's board: the move first, saved at once on the drop, and while it is
 * saved Atlante asks what the notice will say (prova del pezzo 7: reloading within half a second lost the closing,
 * because the save waited for the question). Then the notice, when the save is done and not before `noticeAfter` ms
 * from the drop, so it comes when the card is in Fatto. Nothing if the move was not saved: Plane has already said so
 * and put the card back. */
export async function closeTask({
  workspaceSlug,
  projectId,
  issueId,
  fromStateId,
  toStateId,
  code,
  name,
  move,
  undo,
  noticeAfter = 0,
  t,
}: {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  fromStateId: string;
  toStateId: string;
  code: string;
  name: string;
  move: () => Promise<unknown> | void;
  undo: () => Promise<unknown> | void;
  noticeAfter?: number;
  t: TTranslate;
}): Promise<boolean> {
  const started = performance.now();
  // This closing has its own notice: the update of the task that saves it does not add a second one.
  ownClosings.add(issueId);
  let closing: TAtlanteClosing | null;
  try {
    try {
      await move();
    } catch {
      return false;
    }
    const asked = askClosing(workspaceSlug, projectId, issueId, fromStateId, toStateId);
    if (!(await saved(issueId))) return false;
    closing = await asked;
  } finally {
    ownClosings.delete(issueId);
  }
  await wait(noticeAfter - (performance.now() - started));
  showClosingNotice({ closing, code, name, onUndo: () => void undo(), t });
  return true;
}

/** The green tick on a card (the dragged one, or the one arrived in Fatto open as a column). */
export function addTick(card: HTMLElement, inside: boolean) {
  const tick = document.createElement("span");
  tick.className = "atlante-tick";
  tick.dataset.atlante = "closing-tick";
  tick.setAttribute("aria-hidden", "true");
  Object.assign(tick.style, inside ? { right: "8px", top: "8px" } : { right: "-9px", top: "-9px" });
  tick.innerHTML =
    '<svg width="12" height="12" viewBox="0 0 16 16" fill="none"><path d="M3.5 8.5l3 3 6-6.5" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  if (getComputedStyle(card).position === "static") card.style.position = "relative";
  card.appendChild(tick);
  return tick;
}

/** Fatto open as a column: the card lands where it was left, the tick inside it and the green halo for 900 ms. */
export function greetInColumn(blockId: string) {
  // Plane's card on the board (kanban/block.tsx): the element with the border, named by getIssueBlockId.
  const block = document.getElementById(blockId);
  if (!block) return;
  const tick = addTick(block, true);
  const before = { boxShadow: block.style.boxShadow, borderColor: block.style.borderColor };
  block.style.boxShadow = "0 0 0 3px color-mix(in srgb, var(--border-color-success-strong) 45%, transparent)";
  block.style.borderColor = "var(--border-color-success-strong)";
  window.setTimeout(() => {
    Object.assign(block.style, before);
    tick.style.transition = "opacity 200ms ease";
    tick.style.opacity = "0";
    window.setTimeout(() => tick.remove(), 220);
  }, CLOSING.halo);
}
