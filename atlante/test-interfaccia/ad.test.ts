/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { historyLine } from "@/atlante/task-sheet";
import { adKey } from "@/atlante/text";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const italian = JSON.parse(readFileSync(`${ROOT}packages/i18n/src/locales/it/atlante.json`, "utf8")).atlante;

/** The Italian sentence of a key, with its values in place. */
const t = (key: string, params: Record<string, string> = {}) => {
  let text = key
    .replace(/^atlante\./, "")
    .split(".")
    .reduce<unknown>((node, part) => (node as Record<string, unknown> | undefined)?.[part], italian);
  if (typeof text !== "string") return key;
  for (const [name, value] of Object.entries(params)) text = (text as string).replaceAll(`{${name}}`, value);
  return text as string;
};

describe('"ad" davanti a un nome che comincia per a (prova del 10 novembre)', () => {
  it("ad Annullato, ad Alessandra, ad Approvazione cliente; a Giulia, a Fatto", () => {
    expect(adKey("atlante.sheet.passed", "Approvazione cliente")).toBe("atlante.sheet.passed_ad");
    expect(adKey("atlante.sheet.passed", "Revisione interna")).toBe("atlante.sheet.passed");
    expect(adKey("atlante.home.assign.done", "alessandra")).toBe("atlante.home.assign.done_ad");
    expect(adKey("atlante.home.assign.done", null)).toBe("atlante.home.assign.done");
  });

  it("ogni frase ha la sua gemella con ad nei testi italiani", () => {
    for (const key of [
      "sheet.pass_to",
      "sheet.passed",
      "sheet.history_state",
      "home.done_aria",
      "home.assign.done",
      "approval.to_named",
    ]) {
      const plain = t(`atlante.${key}`);
      const withAd = t(`atlante.${key}_ad`);
      expect(plain).toMatch(/\ba \{/);
      expect(withAd).toBe(plain.replace(/\ba \{/, "ad {"));
    }
  });

  it("lo Storico chiuso dice «la task è passata ad Annullato»", () => {
    expect(historyLine(t, { field: "state", new_value: "Annullato", comment: "" })).toBe(
      "la task è passata ad Annullato"
    );
    expect(historyLine(t, { field: "state", new_value: "Fatto", comment: "" })).toBe("la task è passata a Fatto");
  });
});
