/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The rules of the Sfera di cristallo (compito 03, pezzo 4; regole_sfera.py): when a task is late, the quick filters
 * (the same in every view) and "Solo i clienti che segui".
 */

import { sortBy } from "lodash-es";
import { addDays, isoDay, shownMonday, toDay } from "@/atlante/calendar";
import type { TSferaDelivery, TSferaOptions } from "@/atlante/sfera-options";
import type { TAtlanteBoardIssue } from "@/atlante/types";

/** Late: the delivery passed and the task is not closed. */
export function isLate(issue: Pick<TAtlanteBoardIssue, "atlante_moment" | "target_date">, today: string): boolean {
  return issue.atlante_moment !== "fatto" && !!issue.target_date && issue.target_date < today;
}

export type TFilterIssue = Pick<
  TAtlanteBoardIssue,
  "assignee_ids" | "atlante_client_id" | "atlante_work_type" | "project_id" | "target_date" | "atlante_moment"
>;

/** "Solo i clienti che segui": on at the start for who is project manager without being admin (regole_sfera.py). */
export function onlyFollowedOf(options: TSferaOptions, admin: boolean): boolean {
  return options.onlyFollowed ?? !admin;
}

/** The quick filters, the same in every view: person, clients (and only the followed ones), kind of work, delivery. */
export function applyQuickFilters<T extends TFilterIssue>(
  issues: T[],
  options: TSferaOptions,
  context: { today: string; followed?: string[]; onlyFollowed?: boolean; delivery?: boolean }
): T[] {
  const { today, followed = [], onlyFollowed = false, delivery = true } = context;
  // On Saturday and Sunday "questa settimana" is the one starting on Monday, as in the Home.
  const monday = shownMonday(toDay(today));
  const week = [isoDay(monday), isoDay(addDays(monday, 6))];
  const next = [isoDay(addDays(monday, 7)), isoDay(addDays(monday, 13))];
  const due = (issue: T, choice: TSferaDelivery) => {
    const day = issue.target_date ?? "";
    if (choice === "ritardo") return isLate(issue, today);
    if (choice === "oggi") return day === today;
    if (choice === "settimana") return day >= week[0] && day <= week[1];
    if (choice === "prossima") return day >= next[0] && day <= next[1];
    return true;
  };
  return issues.filter(
    (issue) =>
      (!options.executor || (issue.assignee_ids ?? []).includes(options.executor)) &&
      (!options.clients.length || options.clients.includes(issue.atlante_client_id ?? "")) &&
      (!onlyFollowed || followed.includes(issue.project_id ?? "")) &&
      (!options.workType || issue.atlante_work_type === options.workType) &&
      (!delivery || due(issue, options.delivery))
  );
}

/** The order of the cards in a cell of the Boards of the Sfera, always the same (prova del pezzo 9, segnalazione 5):
 * the most late first, then by delivery, without a delivery last, then by code. With "+ N altre" the same cards are
 * always in sight. */
export function cellOrder<T extends Pick<TAtlanteBoardIssue, "target_date" | "sequence_id" | "id">>(
  issues: T[],
  codeOf: (issue: T) => string
): T[] {
  return sortBy(issues, [(issue) => issue.target_date ?? "9999-12-31", codeOf, (issue) => issue.id]);
}
