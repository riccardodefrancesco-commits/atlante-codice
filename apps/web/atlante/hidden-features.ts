/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Plane features that Atlante hides (docs/specifica/10-funzioni-di-plane.md in zeta3-progetti).
 * Hidden, never deleted: Plane's code stays, so security fixes still apply. To show one again,
 * remove it from here (and, for the menu entries, give back the roles in
 * packages/constants/src/workspace.ts).
 */

/** Project features whose switch is hidden (cycles start off on every new project). */
export const ATLANTE_HIDDEN_PROJECT_FEATURES: readonly string[] = ["cycles"];

/** Personal entries of the side menu, also in "Customize navigation". */
export const ATLANTE_HIDDEN_PERSONAL_NAVIGATION: readonly string[] = ["stickies"];

/** Widgets of the Home, also in "Manage widgets". */
export const ATLANTE_HIDDEN_HOME_WIDGETS: readonly string[] = ["my_stickies"];

/** Commands of the command palette. */
export const ATLANTE_HIDDEN_COMMANDS: readonly string[] = [
  "nav_workspace_analytics",
  "nav_project_cycles",
  "open_project_cycle",
];

/** The Analytics button in the pages of a project's tasks and modules (the menu entry is already hidden). */
export const ATLANTE_SHOW_ANALYTICS = false;

/** Plane's links and promotion (docs, sales, forum, news, "star on GitHub", paid plans, the
 * login page's customer logos and Plane's terms): hidden in Atlante. */
export const ATLANTE_SHOW_PLANE_LINKS = false;

/** A link to Plane's places (GitHub, forum, site), hidden while ATLANTE_SHOW_PLANE_LINKS is off: the items of Plane's
 * pages stay as Plane wrote them, without a condition around (rules reviewer, fine 0.5, point 7). */
export function isPlaneLink(href: string | undefined): boolean {
  return !!href && /^https:\/\/(github\.com\/makeplane|forum\.plane\.so|plane\.so)/.test(href);
}

/** Plane's start date: every task has two dates, "Consegna" (Plane's due date) and "Pubblicazione"
 * (Atlante's), decided by Rick on 22 October (design system, table 16). The field stays, hidden. */
export const ATLANTE_SHOW_START_DATE = false;

/** The clean sheet of a task (screen 9, release 0.5): the header and the sections in place of Plane's content
 * and right column, on the full page, in the side panel and on the phone. Plane's components stay: with false
 * the old layout comes back. Plane's reactions with emoji are not in the sheet: hidden, never deleted. */
export const ATLANTE_TASK_SHEET = true;

/** The reactions with emoji, on the tasks and on the comments: not in the sheet of the task (screen 9,
 * check 10). Hidden, never deleted. */
export const ATLANTE_SHOW_REACTIONS = false;

/** Plane's project lead ("Responsabile") in the Nuovo progetto window: hidden, because in Atlante the responsible
 * person of the tasks is the Account, obligatory in the same window (decision of 28 October). The field stays
 * in Plane's code and in the project settings. */
export const ATLANTE_SHOW_PROJECT_LEAD_IN_CREATE = false;

/** The Home by role (screen 2, release 0.5) has its own greeting with the sentence of the day: Plane's greeting and
 * the picture "no widgets" are hidden, never deleted. */
export const ATLANTE_SHOW_PLANE_GREETING = false;

/** Il tuo lavoro (screen 3): the list needs the whole width, as in the design; Plane's column with the person's
 * profile stays on the other tabs of the profile page. Hidden, never deleted. */
export const ATLANTE_SHOW_PROFILE_SIDEBAR_ON_YOUR_WORK = false;

/** The agency board of release 0.1: the Bacheca and the Elenco of "Tutte le task" in Visualizzazioni. The Sfera di
 * cristallo takes its place (release 0.5; Rick, 10 November): "Tutte le task" goes back to Plane's table. Hidden,
 * never deleted: with true the choice of the layout comes back. */
export const ATLANTE_SHOW_AGENCY_BOARD = false;

/** Plane's "Pubblica progetto" (the project on the web, for whoever has the link): off in Atlante, whose portal of the
 * clients comes with release 0.10 (Rick, 16 November). Hidden in every menu, never deleted; the server refuses it too
 * (apps/api/plane/atlante/publishing.py). */
export const ATLANTE_SHOW_PUBLISH_PROJECT = false;

/** "Preferenze" in the account menu: it opened the same window as "Impostazioni", on another tab (Rick, 31 October).
 * Hidden, never deleted: Preferenze stays a tab of that window. */
export const ATLANTE_SHOW_ACCOUNT_MENU_PREFERENCES = false;

/** Where Atlante's own source code is (AGPL-3.0: the people who use Atlante can have it). */
export const ATLANTE_SOURCE_URL = "https://github.com/riccardodefrancesco-commits/atlante-codice";
