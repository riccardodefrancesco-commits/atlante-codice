/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TIssueActivity } from "@plane/types";
import type { TAtlanteSheet, TAtlanteSheetSectionKey } from "@/atlante/types";
import { adKey } from "@/atlante/text";

/** The sheet of a task (screen 9, approved by Rick on 27 October): the sections, always in this order.
 * "Canali" comes with release 0.6. */
export const SHEET_SECTIONS: TAtlanteSheetSectionKey[] = [
  "descrizione",
  "revisioni",
  "commenti",
  "file",
  "sotto_task",
  "dettagli",
  "storico",
];

export type TSheetMode = "chiusa" | "mezza" | "aperta";

/** What the sheet knows about the task, for the sections that open by themselves. */
export type TSheetFacts = {
  hasDescription: boolean;
  roundInProgress: boolean;
  mention: TAtlanteSheet["mention"];
  roundSince: string | null;
  mySubTask: boolean;
};

/** How a section opens by itself, only when there is something for the person: the description when it
 * has text, Revisioni with a round in progress, Commenti with an @ mention not read, Sotto-task when one is
 * theirs. The others closed. */
export function automaticMode(key: TAtlanteSheetSectionKey, facts: TSheetFacts): TSheetMode {
  if (key === "descrizione") return facts.hasDescription ? "mezza" : "chiusa";
  if (key === "revisioni") return facts.roundInProgress ? "mezza" : "chiusa";
  if (key === "commenti") return facts.mention ? "mezza" : "chiusa";
  if (key === "sotto_task") return facts.mySubTask ? "aperta" : "chiusa";
  return "chiusa";
}

/** When what opens a section by itself happened: a choice of the person older than this gives way. */
function automaticSince(key: TAtlanteSheetSectionKey, facts: TSheetFacts): string | null {
  if (key === "revisioni" && facts.roundInProgress) return facts.roundSince;
  if (key === "commenti") return facts.mention?.at ?? null;
  return null;
}

/** The mode of a section for this person: their own choice wins, until something newer for them arrives
 * (a new round, a new @ mention). */
export function sectionMode(
  key: TAtlanteSheetSectionKey,
  saved: TAtlanteSheet["sections"],
  facts: TSheetFacts
): TSheetMode {
  const choice = saved[key];
  const since = automaticSince(key, facts);
  if (choice && !(since && new Date(since) > new Date(choice.at))) return choice.mode;
  return automaticMode(key, facts);
}

/** The lines of a description, as "Mostra tutto · 12 righe" counts them: paragraphs, list items, line breaks. */
export function descriptionLines(html: string | null | undefined): number {
  if (!html) return 0;
  const blocks = html.match(/<(p|li|h[1-6]|blockquote|pre)\b[^>]*>(?!\s*<\/\1>)/gi)?.length ?? 0;
  const breaks = html.match(/<br\s*\/?>/gi)?.length ?? 0;
  return blocks + breaks;
}

/** True when the description has something written, not only empty paragraphs. */
export function hasText(html: string | null | undefined): boolean {
  if (!html) return false;
  if (/<(img|image-component|table)\b/i.test(html)) return true;
  return (
    html
      .replace(/<[^>]+>/g, "")
      .replace(/&nbsp;/g, " ")
      .trim().length > 0
  );
}

/** The text of a description without the markup, one paragraph per line. */
export function plainText(html: string | null | undefined): string {
  if (!html) return "";
  return html
    .replace(/<(br|\/p|\/li|\/h[1-6]|\/blockquote)\s*\/?>/gi, "\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/\n{2,}/g, "\n")
    .trim();
}

const SHORT_MONTH = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "short" });
const TIME = new Intl.DateTimeFormat("it-IT", { hour: "2-digit", minute: "2-digit", hour12: false });

const startOfDay = (day: Date) => new Date(day.getFullYear(), day.getMonth(), day.getDate()).getTime();

/** "oggi" or "ieri" with the time, otherwise the day ("14 ott"), in the person's local time. */
export function relativeDay(iso: string, now: Date): { kind: "oggi" | "ieri" | "data"; time: string; date: string } {
  const moment = new Date(iso);
  const days = Math.round((startOfDay(now) - startOfDay(moment)) / 86_400_000);
  return {
    kind: days === 0 ? "oggi" : days === 1 ? "ieri" : "data",
    time: TIME.format(moment),
    date: SHORT_MONTH.format(moment).replace(".", ""),
  };
}

// The lines Atlante writes in the history, already in Italian. Plane writes its own in English.
const ATLANTE_LINES = new Set(["atlante_phase", "atlante_task"]);

const CLOSED_FROM = /^ha chiuso la task, da (.+?)\.(?:\s|$)/;
// "torna nella fase X" since 10 November; the lines written before say "torna in X" and stay as they are.
const REOPENED_IN = /^ha riaperto la task: torna (?:nella fase|in) (.+)\.$/;
const TWIN_WINDOW = 60_000;

type TTwinActivity = Pick<
  TIssueActivity,
  "id" | "field" | "actor" | "created_at" | "comment" | "old_value" | "new_value"
>;

const momentOf = (activity: TTwinActivity) => new Date(activity.created_at).getTime();

/** Plane's lines "ha impostato la fase su" that repeat Atlante's "ha chiuso la task, da X" or "ha riaperto la task:
 * torna nella fase Y": the same move by the same person, from X or into Y, a moment apart (Plane writes its line from its
 * worker). One move, one line, as with "Passa a Fatto" (prova del pezzo 7, segnalazione E). Each of Atlante's lines
 * hides at most one of Plane's, the closest: every other change of phase stays in the history (security reviewer). */
export function closingTwins(all: TTwinActivity[]): Set<string> {
  const hidden = new Set<string>();
  const plane = all.filter((activity) => activity.field === "state");
  for (const line of all) {
    if (line.field !== "atlante_task") continue;
    const comment = (line.comment ?? "").trim();
    const closed = CLOSED_FROM.exec(comment);
    const reopened = REOPENED_IN.exec(comment);
    if (!closed && !reopened) continue;
    const distance = (activity: TTwinActivity) => Math.abs(momentOf(activity) - momentOf(line));
    const twin = plane
      .filter(
        (activity) =>
          !hidden.has(activity.id) &&
          activity.actor === line.actor &&
          distance(activity) < TWIN_WINDOW &&
          (closed ? activity.old_value === closed[1] : activity.new_value === reopened?.[1])
      )
      .reduce<TTwinActivity | undefined>(
        (best, activity) => (best && distance(best) <= distance(activity) ? best : activity),
        undefined
      );
    if (twin) hidden.add(twin.id);
  }
  return hidden;
}

/** True for Plane's line that repeats a closing or a reopening of Atlante (see closingTwins). */
export const twinOfClosingLine = (activity: TTwinActivity, all: TTwinActivity[]) =>
  activity.field === "state" && closingTwins(all).has(activity.id);

/** What the last automatic line said, short: "la task è passata a Revisione interna". */
export function historyLine(
  t: (key: string, params?: Record<string, string>) => string,
  activity: Pick<TIssueActivity, "field" | "new_value" | "comment">
): string {
  if (activity.field === "state" && activity.new_value)
    return t(adKey("atlante.sheet.history_state", activity.new_value), { phase: activity.new_value });
  if (activity.field === "assignees") return t("atlante.sheet.history_executor");
  if (activity.field === "target_date") return t("atlante.sheet.history_delivery");
  if (activity.field === "description") return t("atlante.sheet.history_description");
  if (activity.field === "atlante_client") return t("atlante.sheet.history_client");
  if (activity.comment && ATLANTE_LINES.has(activity.field ?? "")) {
    const sentence = activity.comment.split(/(?<=\.)\s/)[0] ?? activity.comment;
    return sentence.length > 70 ? `${sentence.slice(0, 69)}…` : sentence.replace(/\.$/, "");
  }
  return t("atlante.sheet.history_change");
}
