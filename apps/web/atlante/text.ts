/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { i18nInstance } from "@plane/i18n";

/** A text of the translation files where the `useTranslation` hook cannot be used: plain functions that Plane calls
 * while it draws (the columns of a board). In a component use the hook. */
/** "a Giulia", "ad Alessandra", "ad Annullato": the key of the sentence with "ad" when the name that follows begins
 * with an "a", as in "Passa ad Approvazione cliente" (test of 10 November). Every such sentence has its `_ad` twin. */
export const adKey = (key: string, name: string | null | undefined): string =>
  /^a/i.test((name ?? "").trim()) ? `${key}_ad` : key;

/** The article in front of a date, for the sentences that choose it with `{date_art, select, vocale {l''} other {il }}`
 * (riprova breve dell'11 novembre, segnalazione 1: "il 11 nov", "dal 8 novembre"). "vocale": the day is read with a
 * vowel first, 8 (otto) and 11 (undici): "l'11", "dall'8", "all'11". "nessuno": the text is not a day with its number
 * ("oggi", "ieri alle 17:40"), so "Rick oggi" and not "Rick il oggi". The 1 stays "il 1", read "il primo". */
export const dateArticle = (date: string | null | undefined): "vocale" | "consonante" | "nessuno" => {
  const text = (date ?? "").trim();
  if (!/^\d/.test(text)) return "nessuno";
  return /^(8|11)(?!\d)/.test(text) ? "vocale" : "consonante";
};

/** A date and its article together, for a sentence: `t(key, { ...dated("sent", "11 nov 2026") })` gives `sent` and
 * `sent_art`. The one place the interface chooses the article of a date. */
export const dated = <K extends string>(name: K, date: string) =>
  ({ [name]: date, [`${name}_art`]: dateArticle(date) }) as Record<K | `${K}_art`, string>;

/** A text with its values where the hook cannot be used (the stores of Plane): the notice of a closing made from a
 * menu or a field. */
export const atlanteT = (key: string, params?: Record<string, unknown>): string => {
  const text: unknown = i18nInstance.t(key, params);
  return typeof text === "string" ? text : key;
};

export const atlanteText = (key: string): string => {
  const text: unknown = i18nInstance.t(key);
  return typeof text === "string" ? text : key;
};

/** "al 12 nov 2026", "all'8 nov 2026": the article "al" for a date in a sentence written in the code (the Storico of
 * Plane's dates; rules reviewer, fine 0.5, point 18). */
export const toTheDate = (date: string | null | undefined): string => (dateArticle(date) === "vocale" ? "all'" : "al ");

/** The state of an export of Plane, in Italian (segnalazione E del 23 novembre): "In coda", "Completata", "Non
 * riuscita"... An unknown state stays as the server says it. */
export const exportStatus = (status: string | null | undefined): string => {
  const key = `atlante.exports.status.${status ?? ""}`;
  const text = atlanteT(key);
  return text === key ? (status ?? "") : text;
};
