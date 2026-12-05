/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Il tuo lavoro, list view (screen 3, compito 03, pezzo 2): the columns a person chose and whether they see the tasks
 * on the way and the done ones; since pezzo 3 also whether the page opens on the view Calendar. Remembered for each
 * person, on this device, as Plane keeps the display properties of the profile pages.
 */

import { action, makeObservable, observable } from "mobx";

export const YOUR_WORK_COLUMNS = [
  "fatto",
  "codice",
  "cliente",
  "fase",
  "consegna",
  "pubblicazione",
  "urgenza",
  "progetto",
  "esecutore",
  "etichette",
] as const;
export type TYourWorkColumn = (typeof YOUR_WORK_COLUMNS)[number];

/** The ones on at the start; the others the person switches on in "Colonne da vedere". */
export const FIRST_COLUMNS: TYourWorkColumn[] = ["fatto", "codice", "cliente", "fase", "consegna"];
/** Always the same width (regole_home): a column switched off leaves no space. */
export const COLUMN_WIDTH: Record<TYourWorkColumn, number> = {
  fatto: 30,
  codice: 78,
  cliente: 150,
  fase: 190,
  consegna: 130,
  pubblicazione: 130,
  urgenza: 150,
  progetto: 180,
  esecutore: 140,
  etichette: 160,
};

type TSaved = { columns: TYourWorkColumn[]; showComing: boolean; showDone: boolean; calendar: boolean };

class YourWorkOptions {
  person = "";
  columns: TYourWorkColumn[] = FIRST_COLUMNS;
  showComing = true;
  showDone = true;
  /** The view Calendar (pezzo 3); otherwise the layout Plane keeps, Elenco or Bacheca. */
  calendar = false;

  constructor() {
    makeObservable(this, {
      person: observable,
      columns: observable,
      showComing: observable,
      showDone: observable,
      calendar: observable,
      load: action,
      toggleColumn: action,
      setShowComing: action,
      setShowDone: action,
      setCalendar: action,
    });
  }

  private get key() {
    return `atlante-il-tuo-lavoro-${this.person}`;
  }

  load(person: string) {
    if (this.person === person) return;
    this.person = person;
    let saved: Partial<TSaved> = {};
    try {
      saved = JSON.parse(window.localStorage.getItem(this.key) ?? "{}") as Partial<TSaved>;
    } catch {
      saved = {};
    }
    this.columns = (saved.columns ?? FIRST_COLUMNS).filter((column) => YOUR_WORK_COLUMNS.includes(column));
    this.showComing = saved.showComing ?? true;
    this.showDone = saved.showDone ?? true;
    this.calendar = saved.calendar ?? false;
  }

  private save() {
    try {
      const saved: TSaved = {
        columns: this.columns,
        showComing: this.showComing,
        showDone: this.showDone,
        calendar: this.calendar,
      };
      window.localStorage.setItem(this.key, JSON.stringify(saved));
    } catch {
      // only for this visit
    }
  }

  toggleColumn(column: TYourWorkColumn) {
    this.columns = this.columns.includes(column)
      ? this.columns.filter((item) => item !== column)
      : YOUR_WORK_COLUMNS.filter((item) => item === column || this.columns.includes(item));
    this.save();
  }

  setShowComing(value: boolean) {
    this.showComing = value;
    this.save();
  }

  setShowDone(value: boolean) {
    this.showDone = value;
    this.save();
  }

  setCalendar(value: boolean) {
    this.calendar = value;
    this.save();
  }
}

export const yourWorkOptions = new YourWorkOptions();
