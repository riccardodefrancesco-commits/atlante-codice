/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Rules reviewer, fine 0.5, point 23: three rules kept but without a test. "Copia il link" in the menu of the task
 * (docs/decisioni.md, 13 November, choice 9), Duplica outside the public API (choice 12), and the emails the team
 * receives in Italian (17 November), until now checked only by marchio.py.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const source = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

describe("Regole senza test fino al giro di fine 0.5", () => {
  it('il menu della task dice "Copia il link"', () => {
    const common = JSON.parse(source("packages/i18n/src/locales/it/common.json")) as {
      actions?: { copy_link?: string };
      common?: { actions?: { copy_link?: string } };
    };
    expect(common.common?.actions?.copy_link).toBe("Copia il link");
    expect(source("apps/web/components/issues/issue-layouts/quick-action-dropdowns/helper.tsx")).toContain(
      't("common.actions.copy_link")'
    );
  });

  it("Duplica non è nell'API pubblica, solo negli indirizzi interni", () => {
    expect(source("apps/api/plane/atlante/api_urls.py")).not.toMatch(/duplica/i);
    expect(source("apps/api/plane/atlante/urls.py")).toMatch(/duplica\//);
  });

  it("le email che il team riceve sono in italiano", () => {
    const texts = JSON.parse(source("atlante/testi/email.json")) as Record<string, unknown>;
    const pairs = Object.entries(texts).filter(
      (entry): entry is [string, [string, string][]] => entry[0] !== "LEGGIMI" && entry[0] !== "tutti"
    );
    expect(pairs.length).toBeGreaterThan(5);
    const english = pairs.flatMap(([path, list]) =>
      list.filter(([plane]) => source(path).includes(plane)).map(([plane]) => `${path}: ${plane.slice(0, 60)}`)
    );
    expect(english).toEqual([]);
    for (const path of pairs.map(([one]) => one).filter((one) => one.endsWith(".html")))
      expect(source(path)).toContain('lang="it"');
  });
});
