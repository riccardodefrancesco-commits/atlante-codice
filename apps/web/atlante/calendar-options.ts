/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The choices of a calendar (compito 03, pezzo 3; gen10.py, "Visualizza"): month or week, the date it shows, what
 * each task shows, the done ones, the tasks on the way, Saturday and Sunday, the kind of work. Remembered for each
 * person, on this device, as the choices of Il tuo lavoro. The month or week on screen is only for this visit.
 */

import { action, makeObservable, observable } from "mobx";
import { isoDay, shownToday, toDay } from "@/atlante/calendar";
import type { TCalendarLayout } from "@/atlante/calendar";

export type TCalendarWhich = "consegna" | "pubblicazione";
/** What each task shows: the line of the phase, the client's code (or the photo of who works on it, in the
 * project), "Urgente", the code of the task and the project. */
export const CALENDAR_SHOWN = ["cliente", "persona", "fase", "urgente", "codice", "progetto"] as const;
export type TCalendarShown = (typeof CALENDAR_SHOWN)[number];

type TSaved = {
  layout: TCalendarLayout;
  which: TCalendarWhich;
  shown: TCalendarShown[];
  showComing: boolean;
  showDone: boolean;
  weekends: boolean;
  workType: string | null;
  lastProject: string | null;
};

class CalendarOptions {
  person = "";
  layout: TCalendarLayout = "mese";
  which: TCalendarWhich;
  shown: TCalendarShown[];
  showComing = true;
  showDone = true;
  weekends = false;
  workType: string | null = null;
  /** The project of the last "Nuova task", the first choice of the next one. */
  lastProject: string | null = null;
  /** Only for this visit: the person filter of a project, the day on screen and the day chosen on the phone. */
  executor: string | null = null;
  // On Saturday and Sunday the week that starts on Monday, as "questa settimana" everywhere.
  anchor: string = isoDay(shownToday(new Date()));
  chosen: string | null = null;

  constructor(
    private readonly name: string,
    private readonly first: Pick<TSaved, "which" | "shown">
  ) {
    this.which = first.which;
    this.shown = first.shown;
    makeObservable(this, {
      person: observable,
      layout: observable,
      which: observable,
      shown: observable,
      showComing: observable,
      showDone: observable,
      weekends: observable,
      workType: observable,
      lastProject: observable,
      executor: observable,
      anchor: observable,
      chosen: observable,
      load: action,
      setLayout: action,
      setWhich: action,
      toggleShown: action,
      setShowComing: action,
      setShowDone: action,
      setWeekends: action,
      setWorkType: action,
      setLastProject: action,
      setExecutor: action,
      goTo: action,
      goToToday: action,
      choose: action,
    });
  }

  private get key() {
    return `atlante-calendario-${this.name}-${this.person}`;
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
    this.layout = saved.layout === "settimana" ? "settimana" : "mese";
    this.which = saved.which === "consegna" || saved.which === "pubblicazione" ? saved.which : this.first.which;
    this.shown = (saved.shown ?? this.first.shown).filter((item) => CALENDAR_SHOWN.includes(item));
    this.showComing = saved.showComing ?? true;
    this.showDone = saved.showDone ?? true;
    this.weekends = saved.weekends ?? false;
    this.workType = saved.workType ?? null;
    this.lastProject = saved.lastProject ?? null;
    // The day on screen at the start of the visit, as "Oggi" with this person's Saturday and Sunday.
    this.anchor = isoDay(shownToday(new Date(), this.weekends));
  }

  private save() {
    try {
      const saved: TSaved = {
        layout: this.layout,
        which: this.which,
        shown: this.shown,
        showComing: this.showComing,
        showDone: this.showDone,
        weekends: this.weekends,
        workType: this.workType,
        lastProject: this.lastProject,
      };
      window.localStorage.setItem(this.key, JSON.stringify(saved));
    } catch {
      // only for this visit
    }
  }

  setLayout(layout: TCalendarLayout) {
    this.layout = layout;
    this.save();
  }

  setWhich(which: TCalendarWhich) {
    this.which = which;
    this.save();
  }

  toggleShown(item: TCalendarShown) {
    this.shown = this.shown.includes(item) ? this.shown.filter((one) => one !== item) : [...this.shown, item];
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

  setWeekends(value: boolean) {
    this.weekends = value;
    this.save();
  }

  setWorkType(value: string | null) {
    this.workType = value;
    this.save();
  }

  setLastProject(value: string) {
    this.lastProject = value;
    this.save();
  }

  setExecutor(value: string | null) {
    this.executor = value;
  }

  /** Show the month or the week of `day`. */
  goTo(day: string) {
    this.anchor = day;
  }

  /** "Oggi", and every way that opens the calendar on today (the Home too, #101): today, or on Saturday and
   * Sunday the Monday after, as "questa settimana", unless Saturday and Sunday are shown. `today` is the server's
   * day (YYYY-MM-DD). */
  goToToday(today: string) {
    this.anchor = isoDay(shownToday(toDay(today), this.weekends));
  }

  /** On the phone: the day whose tasks are under the month; a second tap on it takes the choice away. */
  choose(day: string | null) {
    this.chosen = day === this.chosen ? null : day;
  }
}

/** Il tuo lavoro: Consegna at the start; on each task Cliente, Fase and Urgente. */
export const yourWorkCalendar = new CalendarOptions("il-tuo-lavoro", {
  which: "consegna",
  shown: ["cliente", "fase", "urgente"],
});

/** The project: Pubblicazione at the start; the photo of who works on the task instead of the client. */
export const projectCalendar = new CalendarOptions("progetto", {
  which: "pubblicazione",
  shown: ["persona", "fase", "urgente"],
});

/** The Sfera di cristallo (pezzo 4): the calendar of the releases, Pubblicazione at the start. */
export const sferaCalendar = new CalendarOptions("sfera", {
  which: "pubblicazione",
  shown: ["cliente", "fase", "urgente"],
});

export type TCalendarOptions = CalendarOptions;
