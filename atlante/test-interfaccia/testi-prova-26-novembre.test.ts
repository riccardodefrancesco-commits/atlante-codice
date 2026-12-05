/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Testi rimasti in inglese nella prova del ramo correzione/fine-0.5 (docs/prove/2026-11-26-correzione-fine-0.5.md,
 * segnalazioni 1, 2, 3 e 6): scritti da Plane nel codice, tradotti sul posto con il segno ATLANTE:.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const source = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

describe("Testi della prova del 26 novembre", () => {
  it("1, Esporta: progetti, Scarica, Non riuscita senza maiuscola", () => {
    const column = source("apps/web/components/exporter/column.tsx");
    expect(column).not.toMatch(/project\(s\)|<div>Download<\/div>/);
    expect(column).toMatch(/progetti/);
    for (const path of ["apps/web/components/exporter/column.tsx", "apps/web/components/exporter/single-export.tsx"])
      expect(source(path)).toMatch(/<span className="normal-case">/);
  });

  it("2, la finestra Elimina etichetta", () => {
    const modal = source("apps/web/components/labels/delete-label-modal.tsx");
    expect(modal).not.toMatch(/Are you sure|This will/);
    expect(modal).toMatch(/Vuoi eliminare l&apos;etichetta/);
  });

  it("3, il titolo della barra delle Impostazioni dello spazio di lavoro", () => {
    const header = source("apps/web/components/settings/workspace/sidebar/header.tsx");
    expect(header).not.toMatch(/Workspace settings/);
    expect(header).toMatch(/t\("workspace_settings\.label"\)/);
  });

  it("6, la pagina di errore 404", () => {
    const page = source("apps/web/app/not-found.tsx");
    expect(page).not.toMatch(/Oops|Something went wrong|Sorry, the page|Go to Home|Page Not Found/);
    expect(page).toMatch(/Vai alla Home/);
  });
});
