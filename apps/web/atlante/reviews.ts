/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type {
  TAtlanteCorrection,
  TAtlanteInternalBlock,
  TAtlanteReference,
  TAtlanteReviewBlock,
  TAtlanteReviews,
} from "@/atlante/types";

/** The three ways the Revisioni section opens (screen 10, "Dentro la task"). */
export type TReviewsMode = "chiusa" | "mezza" | "aperta";

/** The corrections still to make. */
export const toDo = (corrections: TAtlanteCorrection[]) => corrections.filter((row) => !row.done_at).length;

/** The round in progress: the open internal review, or the client's changes still being made. */
export function blockInProgress(reviews: TAtlanteReviews): TAtlanteReviewBlock | undefined {
  return reviews.blocks.find(
    (block) => block.current && (block.kind === "interna" ? block.open : toDo(block.corrections) > 0)
  );
}

/** Half open by itself while a round is in progress, so who enters the task sees where it is; closed otherwise. */
export const initialMode = (reviews: TAtlanteReviews): TReviewsMode => (blockInProgress(reviews) ? "mezza" : "chiusa");

/** The reviewers who have not looked yet. */
export const stillToLook = (block: TAtlanteInternalBlock) => block.reviewers.filter((person) => !person.seen_at);

/** The fields that take a reference written by hand; "immagine" is an attachment, the others nothing. */
export const TYPED_REFERENCES: TAtlanteReference[] = ["minuto", "slide", "pagina", "elemento"];

/** As it shows in the correction: "Slide 3" from a bare "3", the rest as written. */
export function referenceText(kind: TAtlanteReference, reference: string) {
  const value = reference.trim();
  if (kind === "slide" && /^\d+$/.test(value)) return `Slide ${value}`;
  return value;
}

/** Names in Italian: "Giulia", "Giulia e Rick", "Giulia, Rick e Virginia". */
export function namesList(names: string[]) {
  if (names.length <= 1) return names.join("");
  return `${names.slice(0, -1).join(", ")} e ${names[names.length - 1]}`;
}

/** The blocks shown open in the full section: the one in progress and the one right before it (what was
 * asked last); the older ones stay folded, with their summary. */
export function openBlockIds(reviews: TAtlanteReviews) {
  const current = blockInProgress(reviews) ?? reviews.blocks[0];
  const index = reviews.blocks.indexOf(current);
  return new Set(reviews.blocks.slice(index, index + 2).map((block) => block.id));
}
