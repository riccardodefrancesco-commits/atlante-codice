/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * zeta3-progetti#115 (prova del 5 dicembre 2026): la scheda del browser nella pagina di accesso diceva
 * "Sign up - Atlante". Le pagine prima dell'accesso hanno il titolo in italiano scritto nel loro layout, e
 * l'intestazione comune (`AuthHeader`) non lo sovrascrive più con "Sign up" o "Sign in".
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

const TITLES: Record<string, string> = {
  "apps/web/app/(home)/layout.tsx": "Accedi - Atlante",
  "apps/web/app/(all)/sign-up/layout.tsx": "Crea l'account - Atlante",
  "apps/web/app/(all)/accounts/forgot-password/layout.tsx": "Password dimenticata - Atlante",
  "apps/web/app/(all)/accounts/reset-password/layout.tsx": "Nuova password - Atlante",
  "apps/web/app/(all)/accounts/set-password/layout.tsx": "Imposta la password - Atlante",
};

describe("Titolo della scheda nelle pagine prima dell'accesso (#115)", () => {
  for (const [file, title] of Object.entries(TITLES)) {
    it(`${file} ha il titolo "${title}"`, () => {
      const meta = read(file).match(/export const meta[\s\S]*?\];/)?.[0] ?? "";
      expect(meta).toContain(`{ title: "${title}" }`);
    });
  }

  it("l'intestazione delle pagine di accesso non cambia il titolo della scheda", () => {
    const header = read("apps/web/components/auth-screens/header.tsx");
    expect(header).not.toMatch(/<PageHead\b/);
    expect(header).not.toMatch(/document\.title/);
  });

  it("le pagine che usano l'intestazione non cambiano il titolo da sole", () => {
    for (const page of [
      "apps/web/app/(home)/page.tsx",
      "apps/web/app/(all)/sign-up/page.tsx",
      "apps/web/app/(all)/accounts/forgot-password/page.tsx",
      "apps/web/app/(all)/accounts/reset-password/page.tsx",
      "apps/web/app/(all)/accounts/set-password/page.tsx",
      "apps/web/components/auth-screens/auth-base.tsx",
    ]) {
      const text = read(page);
      expect(text, page).not.toMatch(/<PageHead\b/);
      expect(text, page).not.toMatch(/document\.title/);
    }
  });
});
