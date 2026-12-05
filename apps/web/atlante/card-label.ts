/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { daysLeft } from "@/atlante/approval-days";

/** The one label a board card shows, when one is needed (screen 5, approved by Rick on 26 October). */
export type TCardLabel =
  | { kind: "urgente" }
  | { kind: "scegli"; role: string }
  | { kind: "silenzio" }
  | { kind: "attesa"; days: number }
  | { kind: "pronto" }
  | { kind: "da_assegnare" }
  | { kind: "giro_extra"; number: number }
  | { kind: "visto"; seen: number; of: number }
  | { kind: "giro"; round: number; included: number };

export type TCardFacts = {
  priority: string | null | undefined;
  /** The task is done or cancelled: no label is needed any more. */
  closed: boolean;
  toAssign: boolean;
  /** The client's approval in the task's phase: "da_inviare" or "attesa", with the last day to answer. */
  approvalStatus: string | null | undefined;
  approvalConsent: boolean | null | undefined;
  approvalDue: string | null | undefined;
  /** The full revision rounds the client asked, and the ones the contract includes: a round is a request for
   * changes, so with 2 included the third request is the extra one (Rick, 10 November). */
  roundsUsed: number | null | undefined;
  roundsIncluded: number | null | undefined;
  /** While an internal review is open: who has looked, and who has to look. They are the reviewers of the task,
   * not its executor: in "Revisione interna" the executor is who corrects (Rick, 28 October). */
  reviewOpen: boolean | null | undefined;
  seenIds: string[] | null | undefined;
  reviewerIds: string[] | null | undefined;
  /** The role who has the phase still has to choose on the task: the editor while a video is in "Girato" (pezzo 9,
   * docs/proposta-bacheca-di-reparto.md): "Scegli editor e urgenza". */
  chooseRole?: string | null;
  now?: Date;
};

/** At most one row of labels, so the card does not grow: if more are needed the most urgent wins.
 * Urgente first, then the client's labels (table 15), then the others. */
export function cardLabel(facts: TCardFacts): TCardLabel | null {
  if (facts.closed) return null;
  if (facts.priority === "urgent") return { kind: "urgente" };
  // In Girato without editor: who gives out the videos sees at once what is still to assign.
  if (facts.chooseRole) return { kind: "scegli", role: facts.chooseRole };
  if (facts.approvalStatus === "attesa" && facts.approvalDue) {
    const days = daysLeft(facts.approvalDue, facts.now);
    if (days < 0 && !facts.approvalConsent) return { kind: "silenzio" };
    return { kind: "attesa", days };
  }
  if (facts.approvalStatus === "da_inviare") return { kind: "pronto" };
  if (facts.toAssign) return { kind: "da_assegnare" };
  const included = facts.roundsIncluded ?? 2;
  const round = facts.roundsUsed ?? 0;
  // The paid rounds are numbered: "Giro extra 1", "Giro extra 2" (Rick, 11 November).
  if (round > included) return { kind: "giro_extra", number: round - included };
  const reviewers = facts.reviewerIds ?? [];
  if (facts.reviewOpen && reviewers.length > 0) {
    const seen = new Set(facts.seenIds ?? []);
    return { kind: "visto", seen: reviewers.filter((id) => seen.has(id)).length, of: reviewers.length };
  }
  if (round >= 1) return { kind: "giro", round, included };
  return null;
}
