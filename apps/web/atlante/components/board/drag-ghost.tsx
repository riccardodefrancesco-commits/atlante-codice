/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect } from "react";
import { monitorForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { CURVES, MOTION, reducedMotion } from "@/atlante/closed-phases";
import { CLOSING, addTick } from "@/atlante/closing";

const { out: EASE_OUT, in: EASE_IN, standard: EASE_STANDARD } = CURVES;
// The dragged card is above the widened bar and the notices, under the hints only.
const GHOST_LAYER = "1000";

/** The card that follows the pointer while it is dragged on the board (rules of 27 October): the browser's
 * picture of it cannot be moved sideways, so Plane's drag library hides it (kanban/block.tsx) and Atlante draws
 * the card. Where it was, the card stays faded (35%). Over the widened bar of the closed phases it slides to
 * the right of the bar, so the names stay readable; left on a closed phase it goes into its row; left where it
 * cannot go, or with Esc, it goes back to its place. Over Fatto it has the green border; left on the row of Fatto,
 * the green tick appears on its corner, then it flies into the square (pezzo 7, the closing). */
export function AtlanteDragGhost() {
  useEffect(() => {
    let ghost: HTMLElement | null = null;
    let origin: HTMLElement | null = null;
    let start = { left: 0, top: 0 };
    let offset = { x: 0, y: 0 };
    let besideBar = false;
    let green = false;

    // Over Fatto (the row in the bar, or its open column) the card takes the green border: it is being closed.
    const showGreen = (on: boolean) => {
      if (!ghost || on === green) return;
      green = on;
      ghost.style.transition = "border-color 120ms ease";
      ghost.style.borderColor = on ? "var(--border-color-success-strong)" : "";
    };

    const place = (x: number, y: number) => {
      if (!ghost) return;
      // Over the widened bar of the closed phases the card moves to its right.
      const bar = document.querySelector("[data-atlante='closed-phases-drag']")?.getBoundingClientRect();
      const inside = !!bar && x < bar.right + 4 && y < bar.bottom + 40;
      if (inside !== besideBar && !reducedMotion()) {
        besideBar = inside;
        ghost.style.transition = `left ${MOTION.cardSlide}ms ${EASE_OUT}`;
        window.setTimeout(() => ghost && (ghost.style.transition = ""), MOTION.cardSlide + 10);
      }
      ghost.style.left = `${inside && bar ? Math.max(x - offset.x, bar.right + 12) : x - offset.x}px`;
      ghost.style.top = `${y - offset.y}px`;
    };

    const finish = () => {
      ghost?.remove();
      if (origin) origin.style.opacity = "";
      ghost = null;
      origin = null;
      besideBar = false;
      green = false;
    };

    return monitorForElements({
      canMonitor: ({ source }) => source.data?.type === "ISSUE",
      onDragStart: ({ source, location }) => {
        finish();
        origin = source.element;
        const rect = origin.getBoundingClientRect();
        const { clientX, clientY } = location.current.input;
        start = { left: rect.left, top: rect.top };
        offset = { x: clientX - rect.left, y: clientY - rect.top };
        ghost = origin.cloneNode(true) as HTMLElement;
        ghost.removeAttribute("id");
        // The card that is dragged has no menu: no dots, and its first row back in its place (29 October).
        ghost.querySelector('[data-atlante="card-menu"]')?.remove();
        const firstRow = ghost.querySelector<HTMLElement>('[data-atlante="card-first-row"]');
        if (firstRow) firstRow.style.paddingRight = "0";
        Object.assign(ghost.style, {
          position: "fixed",
          margin: "0",
          left: `${rect.left}px`,
          top: `${rect.top}px`,
          width: `${rect.width}px`,
          zIndex: GHOST_LAYER,
          pointerEvents: "none",
          transform: "rotate(1.5deg)",
          boxShadow: "0 30px 60px -12px rgba(41, 47, 61, 0.25)",
        });
        ghost.setAttribute("aria-hidden", "true");
        ghost.dataset.atlante = "drag-ghost";
        document.body.appendChild(ghost);
        origin.style.opacity = "0.35";
      },
      onDrag: ({ location }) => {
        place(location.current.input.clientX, location.current.input.clientY);
        showGreen(!!location.current.dropTargets[0]?.data?.atlanteDone);
      },
      onDrop: ({ location }) => {
        const current = ghost;
        if (!current || reducedMotion()) return finish();
        const target = location.current.dropTargets[0];
        if (target?.data?.atlanteClosedPhase && target.data.atlanteDone) {
          // Closed in Fatto: the tick on the corner (240 ms), a pause (80 ms), then into the square (200 ms).
          showGreen(true);
          addTick(current, false);
          const square = (
            target.element.firstElementChild?.firstElementChild ?? target.element
          ).getBoundingClientRect();
          window.setTimeout(() => {
            const left = parseFloat(current.style.left);
            const top = parseFloat(current.style.top);
            current.style.transformOrigin = "left top";
            current
              .animate(
                [
                  { transform: "rotate(1.5deg)", opacity: 1 },
                  {
                    transform: `translate(${square.left + 4 - left}px, ${square.top + 4 - top}px) scale(0.12)`,
                    opacity: 0,
                  },
                ],
                { duration: CLOSING.fly, easing: EASE_IN, fill: "forwards" }
              )
              .addEventListener("finish", finish);
          }, CLOSING.tick + CLOSING.pause);
          return;
        }
        if (target?.data?.atlanteClosedPhase) {
          // Into the row of the closed phase.
          const row = target.element.getBoundingClientRect();
          const left = parseFloat(current.style.left);
          const top = parseFloat(current.style.top);
          current.style.transformOrigin = "left top";
          current
            .animate(
              [
                { transform: "rotate(1.5deg)", opacity: 1 },
                { transform: `translate(${row.left + 20 - left}px, ${row.top + 6 - top}px) scale(0.12)`, opacity: 0 },
              ],
              { duration: MOTION.cardIn, easing: EASE_IN, fill: "forwards" }
            )
            .addEventListener("finish", finish);
          return;
        }
        if (location.current.dropTargets.length === 0) {
          // Left where it cannot go, or Esc: back to its place.
          current
            .animate(
              [
                { left: current.style.left, top: current.style.top, transform: "rotate(1.5deg)" },
                { left: `${start.left}px`, top: `${start.top}px`, transform: "none" },
              ],
              {
                duration: MOTION.cardBack,
                easing: EASE_STANDARD,
                fill: "forwards",
              }
            )
            .addEventListener("finish", finish);
          return;
        }
        finish();
      },
    });
  }, []);
  return null;
}
