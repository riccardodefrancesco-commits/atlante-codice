/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The left menu on the phone (zeta3-progetti#80). Below 768 px it always starts closed, whatever was saved the last
 * time (riprova of the pulizia 0.5, segnalazione 1: opened, then reloaded, it stayed open over the page).
 */

/** Below this width Atlante is on the phone: the menu opens above the page and starts closed. */
export const PHONE_WIDTH = 768;

/** Whether the left menu is closed when Atlante opens; undefined when nothing was saved (Plane decides). */
export function sidebarCollapsedAtStart(saved: string | null, width: number): boolean | undefined {
  if (width < PHONE_WIDTH) return true;
  return saved === null ? undefined : saved === "true";
}

/** The state at the start, read from the browser: where the store is created, so nobody sees it open first. */
export function sidebarCollapsedInBrowser(): boolean | undefined {
  if (typeof window === "undefined") return undefined;
  try {
    return sidebarCollapsedAtStart(window.localStorage.getItem("app_sidebar_collapsed"), window.innerWidth);
  } catch {
    return window.innerWidth < PHONE_WIDTH ? true : undefined;
  }
}
