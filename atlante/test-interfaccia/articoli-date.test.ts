/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The article in front of a date (riprova breve dell'11 novembre, segnalazione 1): "l'11 nov", "dall'8 nov", never
 * "il 11", "dal 8". The sentences are composed here with the same library the interface uses.
 */

import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { dateArticle, dated, toTheDate } from "@/atlante/text";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
// The library of i18next-icu, the one that composes the sentences of the interface.
const icu = createRequire(`${ROOT}packages/i18n/node_modules/i18next-icu/package.json`);
const { IntlMessageFormat } = icu("intl-messageformat") as {
  IntlMessageFormat: new (message: string, locale: string) => { format: (values: Record<string, unknown>) => string };
};
const italian = JSON.parse(readFileSync(`${ROOT}packages/i18n/src/locales/it/atlante.json`, "utf8")).atlante;

const sentence = (key: string): string => {
  const text = key.split(".").reduce<unknown>((node, part) => (node as Record<string, unknown>)?.[part], italian);
  if (typeof text !== "string") throw new Error(`manca la frase ${key}`);
  return text;
};
const say = (key: string, values: Record<string, unknown>) => new IntlMessageFormat(sentence(key), "it").format(values);

/** Every sentence that has a date after an article. */
const SENTENCES = [
  "approval.waiting_text",
  "approval.reminder_text",
  "approval.consent_text",
  "approval.approved_text",
  "approval.changes_text",
  "approval.silent_done_text",
  "materials.waiting_since",
  "materials.text",
  "materials.text_fixed_date",
  "reviews.since",
  "reviews.seen_on",
  "reviews.done_by",
  "sheet.created_by_on",
  "sfera.your_work.coming_from",
  "sfera.your_work.done_on",
  "sfera.your_work.closed_on",
];

describe("l'articolo davanti alle date", () => {
  it("otto e undici cominciano per vocale; oggi e ieri non vogliono l'articolo", () => {
    expect(dateArticle("8 nov")).toBe("vocale");
    expect(dateArticle("11 nov 2026")).toBe("vocale");
    expect(dateArticle("8")).toBe("vocale");
    for (const day of ["1 nov", "2 nov", "10 nov", "12 nov 2026", "18 nov", "28 ott", "80", "110"])
      expect(dateArticle(day)).toBe("consonante");
    for (const text of ["oggi", "ieri alle 17:40", "", null, undefined]) expect(dateArticle(text)).toBe("nessuno");
    expect(dated("sent", "11 nov")).toEqual({ sent: "11 nov", sent_art: "vocale" });
  });

  it("l'11, L'11, dall'11, all'8; il 12, Il 12, dal 12, al 9", () => {
    expect(
      say("approval.waiting_text", {
        to: "a Delta Vini",
        who: "Rick Prova",
        ...dated("sent", "11 nov 2026"),
        ...dated("due", "8 dic 2026"),
      })
    ).toBe(
      "Inviato a Delta Vini l'11 nov 2026 da Rick Prova. Il cliente ha tempo fino all'8 dic 2026 compreso per approvarlo o chiedere modifiche."
    );
    expect(
      say("approval.waiting_text", {
        to: "al cliente",
        who: "Rick Prova",
        ...dated("sent", "12 nov 2026"),
        ...dated("due", "27 nov 2026"),
      })
    ).toContain("Inviato al cliente il 12 nov 2026 da Rick Prova. Il cliente ha tempo fino al 27 nov 2026 compreso");
    const reminder = say("approval.reminder_text", {
      ...dated("reminder", "11 nov 2026"),
      ...dated("due", "7 nov 2026"),
      ...dated("after", "8 nov 2026"),
    });
    expect(reminder).toContain("L'11 nov 2026 è il giorno del promemoria");
    expect(reminder).toContain("entro il 7 nov 2026, dall'8 nov 2026 il lavoro si considera approvato");
    expect(say("approval.silent_done_text", { who: "Rick", phase: "Fatto", ...dated("date", "12 nov 2026") })).toMatch(
      /^Il 12 nov 2026, dopo 15 giorni/
    );
    expect(say("approval.silent_done_text", { who: "Rick", phase: "Fatto", ...dated("date", "11 nov 2026") })).toMatch(
      /^L'11 nov 2026, dopo 15 giorni/
    );
    expect(say("reviews.since", dated("date", "11 nov"))).toBe("dall'11 nov");
    expect(say("reviews.since", dated("date", "10 nov"))).toBe("dal 10 nov");
    expect(say("reviews.seen_on", { time: "12:16", ...dated("date", "11 nov") })).toBe("Visto l'11 nov alle 12:16");
    expect(say("reviews.done_by", { who: "Virginia", ...dated("date", "8 nov") })).toBe("fatta da Virginia l'8 nov");
    expect(say("materials.waiting_since", dated("date", "8 nov 2026"))).toBe("In attesa dall'8 nov 2026");
    expect(say("sfera.your_work.coming_from", dated("day", "11 nov"))).toBe("Tocca a te dall'11 nov");
    expect(say("sfera.your_work.done_on", dated("day", "8 nov"))).toBe("Hai finito l'8 nov");
    expect(say("sfera.your_work.closed_on", { name: "Davide", ...dated("day", "9 nov") })).toBe(
      "Chiusa da Davide il 9 nov"
    );
  });

  it("Creata da: Rick Prova l'11 nov, Rick Prova il 14 ott, Rick Prova oggi (prima: il oggi)", () => {
    expect(say("sheet.created_by_on", { name: "Rick Prova", ...dated("date", "11 nov") })).toBe("Rick Prova l'11 nov");
    expect(say("sheet.created_by_on", { name: "Rick Prova", ...dated("date", "14 ott") })).toBe("Rick Prova il 14 ott");
    expect(say("sheet.created_by_on", { name: "Rick Prova", ...dated("date", "oggi") })).toBe("Rick Prova oggi");
    expect(say("sheet.created_by_on", { name: "Rick Prova", ...dated("date", "ieri") })).toBe("Rick Prova ieri");
  });

  it("nessuna frase tiene l'articolo fisso davanti a una data", () => {
    const fixed = /\b(il|dal|al|del|nel|sul) \{(date|day|sent|due|after|reminder|when|from|until)\}/i;
    const found: string[] = [];
    const walk = (node: unknown, path: string) => {
      if (typeof node === "string") {
        if (fixed.test(node)) found.push(path);
      } else if (node && typeof node === "object")
        for (const [key, value] of Object.entries(node)) walk(value, path ? `${path}.${key}` : key);
    };
    walk(italian, "");
    expect(found).toEqual([]);
    for (const key of SENTENCES) expect(sentence(key)).toContain("_art, select, vocale {");
  });

  it("chi usa quelle frasi passa la data con il suo articolo", () => {
    const files: string[] = [];
    const collect = (folder: string) => {
      for (const entry of readdirSync(folder, { withFileTypes: true })) {
        if (entry.isDirectory()) collect(`${folder}/${entry.name}`);
        else if (/\.tsx?$/.test(entry.name)) files.push(`${folder}/${entry.name}`);
      }
    };
    collect(`${ROOT}apps/web/atlante`);
    const sources = files.map((file) => readFileSync(file, "utf8"));
    for (const key of SENTENCES) {
      const name = key.split(".").pop() as string;
      // The two sentences of the materials are chosen in one call, from values built with dated().
      const quoted = `"atlante.${key}"`;
      const users = sources.filter((source) => source.includes(quoted));
      expect(users.length, key).toBeGreaterThan(0);
      for (const source of users) {
        const at = source.indexOf(quoted);
        const around = source.slice(Math.max(0, at - 700), at + 400);
        expect(around.includes("dated("), `${name}: manca dated()`).toBe(true);
      }
    }
  });
});

describe("Lo Storico delle date di Plane (revisore delle regole, fine 0.5, punto 18)", () => {
  it('"all\'8", "all\'11", "al 12"', () => {
    expect(toTheDate("8 nov 2026")).toBe("all'");
    expect(toTheDate("11 nov 2026")).toBe("all'");
    expect(toTheDate("12 nov 2026")).toBe("al ");
  });
});
