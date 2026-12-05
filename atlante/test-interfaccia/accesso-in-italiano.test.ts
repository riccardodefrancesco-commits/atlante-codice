/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Segnalazione E del 23 novembre, scelta di Rick del 24: chi non è ancora entrato (la schermata di accesso, senza una
 * lingua salvata nel browser) vede Atlante in italiano, non in inglese.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const instance = readFileSync(`${ROOT}packages/i18n/src/core/instance.ts`, "utf8");

describe("La schermata di accesso in italiano", () => {
  it("senza una lingua salvata si parte dall'italiano", () => {
    expect(instance).toMatch(/const ATLANTE_START_LANGUAGE = "it";/);
    expect(instance).toMatch(/localStorage\.getItem\(LANGUAGE_STORAGE_KEY\) \|\| ATLANTE_START_LANGUAGE/);
    expect(instance).not.toMatch(/localStorage\.getItem\(LANGUAGE_STORAGE_KEY\) \|\| FALLBACK_LANGUAGE/);
  });

  it("i testi della schermata di accesso ci sono in italiano", () => {
    const texts = JSON.parse(readFileSync(`${ROOT}packages/i18n/src/locales/it/atlante.json`, "utf8")) as Record<
      string,
      unknown
    >;
    const all = JSON.stringify(texts);
    expect(all).toContain("Accedi ad Atlante.");
    expect(all).toContain("La gestione dei progetti di Zeta3.");
  });
});
