/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * #104, scelta di Rick del 26 novembre (strada A): "Calendario delle uscite" e "Tutto il team" della Home aprono
 * sempre "Tutto il lavoro", la vista della Sfera che non si salva, nel modo giusto. Prima lavoravano sopra l'ultima
 * vista salvata aperta: compariva "Hai cambiato <vista>" e un Salva per abitudine la cambiava.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { draftSferaOptions } from "@/atlante/sfera-options";
import { ALL_WORK } from "@/atlante/sfera-views";
import type { TAtlanteSferaViewSettings } from "@/atlante/types";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const home = readFileSync(`${ROOT}apps/web/atlante/components/home/home.tsx`, "utf8");

const PRODUZIONE_VIDEO: TAtlanteSferaViewSettings = {
  ...ALL_WORK,
  columns: "fasi",
  rows: "persona",
  workType: "video",
};

describe("La Home apre «Tutto il lavoro» (#104)", () => {
  it("dalla vista salvata «Produzione video» al calendario delle uscite di Tutto il lavoro", () => {
    const options = draftSferaOptions(ALL_WORK);
    options.set("rows", "cliente");
    options.openView("vista-produzione-video", PRODUZIONE_VIDEO, { state_group: ["started"] });
    options.openAllWork("calendario");
    expect(options.viewId).toBeNull();
    expect(options.view).toBe("calendario");
    // Tutto il lavoro come la persona l'aveva lasciato, con i suoi Filtri da rimettere quando si apre la Sfera.
    expect(options.workType).toBeNull();
    expect(options.rows).toBe("cliente");
    expect(options.takeFiltersToPut()).toEqual({ state_group: ["started"] });
    expect(options.takeFiltersToPut()).toBeNull();
  });

  it("«Tutto il team»: Tutto il lavoro in bacheca con le righe per persona", () => {
    const options = draftSferaOptions(ALL_WORK);
    options.openView("vista-produzione-video", PRODUZIONE_VIDEO, {});
    options.openAllWork("bacheca", "persona");
    expect([options.viewId, options.view, options.rows]).toEqual([null, "bacheca", "persona"]);
  });

  it("da Tutto il lavoro resta Tutto il lavoro, e i Filtri non si toccano", () => {
    const options = draftSferaOptions(ALL_WORK);
    options.openAllWork("calendario");
    expect(options.viewId).toBeNull();
    expect(options.takeFiltersToPut()).toBeNull();
  });

  it("la Home usa openAllWork e non cambia più la vista sullo schermo", () => {
    expect(home).toMatch(/sferaOptions\.openAllWork\("calendario"\)/);
    expect(home).toMatch(/sferaOptions\.openAllWork\("bacheca", "persona"\)/);
    expect(home).not.toMatch(/sferaOptions\.set\("view"/);
  });
});
