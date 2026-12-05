/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

describe("Silenzio-assenso da confermare (Rick, 10 novembre)", () => {
  it("finché nessuno conferma c'è ancora Chiedi modifiche, accanto a Conferma l'approvazione", () => {
    const box = read("apps/web/atlante/components/phases/approval-box.tsx");
    expect(box).toContain('(content.action === "answer" || content.action === "confirm") && (');
    expect(box).toContain("{approval.to_confirm && (");
    const { atlante } = JSON.parse(read("packages/i18n/src/locales/it/atlante.json"));
    expect(atlante.approval.silent_text).toContain("registrale con «Chiedi modifiche»: contano come un giro normale.");
    expect(atlante.approval.asking_late).toBe(
      "La richiesta arriva dopo i 15 giorni: conta come un giro normale e lo Storico lo segna."
    );
  });
});

describe("Chiedi modifiche riparte vuoto (prova del 15 novembre)", () => {
  it("dopo una richiesta registrata, e ogni volta che si apre, il modulo non tiene il testo di prima", () => {
    const box = read("apps/web/atlante/components/phases/approval-box.tsx");
    // Dopo la risposta salvata: testo, tipo di modifica e correzioni tornano come all'inizio.
    const saved = box.slice(box.indexOf("onAnswered(next);"), box.indexOf("await refreshTask("));
    for (const reset of ['setNote("");', "setCounts(true);", "setRows([]);"]) expect(saved).toContain(reset);
    // E quando si preme "Chiedi modifiche": vuoto prima di mostrarsi.
    const opening = box.slice(box.indexOf("setAsking(true);") - 160, box.indexOf("setAsking(true);"));
    for (const reset of ['setNote("");', "setCounts(true);", "setRows([]);"]) expect(opening).toContain(reset);
  });
});
