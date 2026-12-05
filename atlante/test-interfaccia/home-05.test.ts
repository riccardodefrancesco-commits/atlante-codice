/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The Home by role (compito 03, pezzo 2): how "Da fare" groups its rows and what a chosen day keeps.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import {
  ACCOUNT_SETTINGS_ANCHOR,
  accountSettingsPath,
  groupByClient,
  groupByDay,
  groupByPerson,
  groupByType,
  onDay,
} from "@/atlante/home";
import type { TAtlanteWorkRow } from "@/atlante/types";

const row = (title: string, more: Partial<TAtlanteWorkRow> = {}): TAtlanteWorkRow => ({
  id: title,
  project_id: "p",
  code: "ALBV-1",
  title,
  project_name: "Video",
  client: { code: "ALF", name: "Alfa Biscotti", color: "#E5484D" },
  phase: {
    state_id: "s",
    name: "In montaggio",
    color: "#F59E0B",
    group: "started",
    key: "montaggio",
    client_phase: false,
  },
  due: "2026-10-27",
  late: false,
  published: null,
  priority: "medium",
  urgency: "Standard",
  work_type: "video",
  work_type_name: "Video",
  executor_ids: ["virginia"],
  labels: [],
  part: "adesso",
  note: "",
  template: "video",
  bucket: "oggi",
  ...more,
});

const labels = {
  ritardo: "In ritardo",
  oggi: "Oggi · martedì 27",
  domani: "Domani · mercoledì 28",
  settimana: "Entro venerdì 30",
};

describe("Da fare, per giorno", () => {
  it("in ritardo, oggi, domani, entro venerdì, solo i gruppi con righe; dentro prima l'urgenza", () => {
    const rows = [
      row("Video backstage sfilata", { bucket: "settimana", due: "2026-10-30" }),
      row("Montaggio stories evento"),
      row("Montaggio intervista chef", { bucket: "ritardo", due: "2026-10-26", late: true }),
      row("Montaggio reel listino", { priority: "urgent" }),
    ];
    const groups = groupByDay(rows, labels);
    expect(groups.map((group) => group.label)).toEqual(["In ritardo", "Oggi · martedì 27", "Entro venerdì 30"]);
    expect(groups[0].red).toBe(true);
    expect(groups[1].rows.map((item) => item.title)).toEqual(["Montaggio reel listino", "Montaggio stories evento"]);
  });

  it("il numero del gruppo conta anche le righe che la Home non mostra", () => {
    expect(groupByDay([row("Uno", { bucket: "ritardo" })], labels, { ritardo: 57 })[0].count).toBe(57);
  });
});

describe("Da fare, gli altri raggruppamenti", () => {
  it("per cliente in ordine alfabetico, dentro per consegna", () => {
    const rows = [
      row("Spot", { client: { code: "DEL", name: "Delta Vini", color: "#F59E0B" }, due: "2026-10-28" }),
      row("Reel", { due: "2026-10-29" }),
      row("Stories", { due: "2026-10-27" }),
    ];
    const groups = groupByClient(rows, "Senza cliente");
    expect(groups.map((group) => group.label)).toEqual(["Alfa Biscotti", "Delta Vini"]);
    expect(groups[0].rows.map((item) => item.title)).toEqual(["Stories", "Reel"]);
  });

  it("per tipo di lavoro, e senza tipo in un gruppo suo", () => {
    const groups = groupByType([row("A"), row("B", { work_type: null, work_type_name: "" })], "Senza tipo di lavoro");
    expect(groups.map((group) => group.label)).toEqual(["Senza tipo di lavoro", "Video"]);
  });

  it("per persona: prima in ritardo, poi chi ha più task; chi coordina vede solo le consegne di oggi", () => {
    const rows = [
      row("Tardi", { bucket: "ritardo", executor_ids: ["giulia"] }),
      row("Oggi 1", { executor_ids: ["elena"] }),
      row("Oggi 2", { executor_ids: ["elena"] }),
      row("Oggi 3", { executor_ids: ["marco"] }),
      row("Venerdì", { bucket: "settimana", executor_ids: ["marco"] }),
    ];
    const names: Record<string, string> = { elena: "Elena", marco: "Marco", giulia: "Giulia" };
    const groups = groupByPerson(rows, (id) => names[id], labels, true);
    expect(groups.map((group) => [group.label, group.rows.length])).toEqual([
      ["In ritardo", 1],
      ["Elena", 2],
      ["Marco", 1],
    ]);
  });

  it("un giorno scelto tiene solo le sue consegne", () => {
    const rows = [row("Martedì"), row("Mercoledì", { due: "2026-10-28" })];
    expect(onDay(rows, "2026-10-28").map((item) => item.title)).toEqual(["Mercoledì"]);
    expect(onDay(rows, null)).toHaveLength(2);
  });
});

describe("Progetti senza Account (Rick, 10 novembre)", () => {
  const ROOT = fileURLToPath(new URL("../../", import.meta.url));
  const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

  it("Scegli l'Account porta alle impostazioni del progetto, dove ci sono i ruoli e l'avviso giallo", () => {
    expect(accountSettingsPath("zeta3-prova", "p1")).toBe("/zeta3-prova/settings/projects/p1/states/#atlante-ruoli");
    const settings = read("apps/web/atlante/components/phases/phase-settings.tsx");
    expect(settings).toContain("id={ACCOUNT_SETTINGS_ANCHOR}");
    expect(settings).toContain('data-atlante="account-missing-settings"');
    expect(ACCOUNT_SETTINGS_ANCHOR).toBe("atlante-ruoli");
  });

  it("una riga per progetto, cinque righe e poi le altre si aprono; vuoto non si vede", () => {
    const panel = read("apps/web/atlante/components/home/panels.tsx");
    expect(panel).toContain("const WITHOUT_ACCOUNT_SHOWN = 5;");
    expect(panel).toContain("if (!panel.rows.length) return null;");
    expect(panel).toContain("onClick={() => setAll(true)}");
    const { atlante } = JSON.parse(read("packages/i18n/src/locales/it/atlante.json"));
    expect(atlante.home.without_account.title).toBe("Progetti senza Account");
    expect(atlante.home.without_account.choose).toBe("Scegli l'Account");
    expect(atlante.home.without_account.more).toBe("{count, plural, one {e un altro} other {e altri #}}");
  });

  it("il numero dice quali task sono e, sul telefono, il link sta sotto il nome (Rick, 11 novembre)", () => {
    const { atlante } = JSON.parse(read("packages/i18n/src/locales/it/atlante.json"));
    expect(atlante.home.without_account.tasks).toBe(
      "{count, plural, one {# task senza responsabile} other {# task senza responsabile}}"
    );
    const panel = read("apps/web/atlante/components/home/panels.tsx");
    const block = panel.slice(panel.indexOf(`data-atlante="senza-account-riga"`) - 200);
    // In colonna sotto i 768 px (nome, numero, link), in riga da lì in su; il nome non si taglia sul telefono.
    expect(block).toContain('className="flex min-w-0 flex-1 flex-col gap-1 md:flex-row md:items-center md:gap-2.5"');
    expect(block).toContain('className="font-medium text-primary md:truncate"');
    expect(block.indexOf("{row.name}")).toBeLessThan(block.indexOf('data-atlante="scegli-account"'));
  });
});
