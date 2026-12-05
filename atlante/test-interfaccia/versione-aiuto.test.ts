/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The menu Aiuto shows the version of Atlante, the same as "Informazioni su Atlante", never the number of Plane in
 * apps/web/package.json (prova della pulizia 0.5, segnalazione 3).
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

describe("versione nel menu Aiuto", () => {
  it("is the version of Atlante, with the words of Informazioni su Atlante", () => {
    const help = read("apps/web/components/global/version-number.tsx");
    expect(help).not.toContain("packageJson.version");
    expect(help).toContain('t("atlante.about.version", { version: atlanteVersionLabel() })');
    expect(read("apps/web/atlante/components/about-dialog.tsx")).toContain(
      't("atlante.about.version", { version: atlanteVersionLabel() })'
    );
  });

  it("starts at the same left margin as the items above it", () => {
    // The menu puts the footer bare under the list: the items sit at 12px (list 4px + row 8px), so the version needs px-3
    const menu = read("apps/web/components/workspace/sidebar/help-section/root.tsx");
    expect(menu).toMatch(
      /className="px-3 pb-2 text-11 text-secondary">\s*\{\/\* ATLANTE:[^*]*\*\/\}\s*<PlaneVersionNumber \/>/
    );
  });
});
