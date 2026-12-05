/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * "Nel punto giusto" (pezzo 5, Notifiche): the sheet of the task opens on the section a notice is about, Revisioni
 * for "Da guardare" and "Correzioni", the comment for a mention, Dettagli for "Consegna spostata"; with "Aperta qui
 * dalla notifica" over it. Only for this opening: nothing is remembered.
 */

import { action, makeObservable, observable } from "mobx";

/** "consegna": the box at the top of the sheet, with Fase, Urgenza and Consegna. "titolo": the title, ready to
 * change ("Apri" of the notice of a copy, pezzo 8). */
export type TSheetFocusSection = "revisioni" | "commenti" | "dettagli" | "consegna" | "titolo";

class SheetFocus {
  issueId: string | null = null;
  section: TSheetFocusSection | null = null;
  commentId: string | null = null;

  constructor() {
    makeObservable(this, {
      issueId: observable,
      section: observable,
      commentId: observable,
      set: action,
      clear: action,
    });
  }

  set(issueId: string, section: TSheetFocusSection | undefined, commentId?: string | null) {
    this.issueId = section ? issueId : null;
    this.section = section ?? null;
    this.commentId = commentId ?? null;
  }

  clear() {
    this.issueId = null;
    this.section = null;
    this.commentId = null;
  }

  /** The section of this task the notice asked for, if any. */
  of(issueId: string): TSheetFocusSection | null {
    return this.issueId === issueId ? this.section : null;
  }
}

export const sheetFocus = new SheetFocus();
