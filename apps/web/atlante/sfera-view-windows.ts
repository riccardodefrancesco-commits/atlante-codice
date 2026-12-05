/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { action, makeObservable, observable } from "mobx";
import type { TAtlantePhaseColumn, TAtlanteSferaView } from "@/atlante/types";

/** What the menu of the views asks the page of the Sfera to open (compito 03, pezzo 9): the menu is in the bar, the
 * windows are drawn by the page, which has the tasks and the filters. */
class SferaViewWindows {
  /** "Nuova vista" (from zero), "Salva come nuova vista" (from the screen), "Modifica" and "Duplica" of a view. */
  dialog: { mode: "screen" | "new" | "edit" | "copy"; view?: TAtlanteSferaView } | null = null;
  /** "Elimina": the view to take away, after the question. */
  deleting: TAtlanteSferaView | null = null;
  /** A new task from the screen: with the + of a column, born in that phase. */
  newTask: { column: TAtlantePhaseColumn | null } | null = null;
  /** While the Sfera is on the screen: the view the person is looking at and what a task made from there takes.
   * "Nuova task" at the top (Plane's button, in every page) follows it: with the columns by moment there is no + on
   * the columns, and the task starts from the first phase of the template of the project chosen. */
  screen: { viewName: string; workType: string | null; clientId: string | null } | null = null;

  constructor() {
    makeObservable(this, {
      dialog: observable.ref,
      deleting: observable.ref,
      newTask: observable.ref,
      screen: observable.ref,
      setScreen: action,
      open: action,
      askDelete: action,
      addTask: action,
      close: action,
    });
  }

  open(mode: "screen" | "new" | "edit" | "copy", view?: TAtlanteSferaView) {
    this.dialog = { mode, view };
  }

  askDelete(view: TAtlanteSferaView) {
    this.deleting = view;
  }

  addTask(column: TAtlantePhaseColumn | null) {
    this.newTask = { column };
  }

  setScreen(screen: SferaViewWindows["screen"]) {
    this.screen = screen;
  }

  close() {
    this.dialog = null;
    this.deleting = null;
    this.newTask = null;
  }
}

export const sferaViewWindows = new SferaViewWindows();
