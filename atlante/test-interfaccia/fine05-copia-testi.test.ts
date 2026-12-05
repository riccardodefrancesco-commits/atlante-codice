/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Rules reviewer, end of release 0.5 (23 November 2026), part C: rules of the copy of Plane and Italian in the
 * interface code, where marchio.py and italiano.py do not look (they read only the translation files).
 * - CLAUDE.md of atlante, "Regole della copia": every line changed in a file of Plane, a removed one too, has its
 *   ATLANTE: mark on the line or right above; a block of Plane is not wrapped in a condition (rule of 16 November).
 * - docs/regole/coerenza.md:7-8: everything visible in Italian, "Plane" never; no long dash (CLAUDE.md of
 *   zeta3-progetti); the glossary (line 29: Consegna and Pubblicazione, not "Data di inizio").
 * - CLAUDE.md of atlante: our new texts live in the translation files; our files start with our licence note.
 * Every check that does not hold today is an `it.fails`: when it is fixed, the test says the mark must go.
 */

import { execFileSync } from "node:child_process";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { ATLANTE_SHOW_START_DATE } from "@/atlante/hidden-features";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const source = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");
const BASE = "6c16585"; // the Plane we started from (atlante/modifiche-a-plane.md)
const git = (...args: string[]) => execFileSync("git", args, { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 26 });

/** Files of a folder, recursively, that match. */
function files(folder: string, pattern: RegExp): string[] {
  return readdirSync(`${ROOT}${folder}`).flatMap((name) => {
    const path = `${folder}/${name}`;
    if (name === "node_modules" || name.startsWith(".")) return [];
    if (statSync(`${ROOT}${path}`).isDirectory()) return files(path, pattern);
    return pattern.test(name) ? [path] : [];
  });
}

/** Lines that are code, not comments or imports, as "file:line: text". */
function codeLines(paths: string[], pattern: RegExp): string[] {
  return paths.flatMap((path) =>
    source(path)
      .split("\n")
      .flatMap((line, index) => {
        const text = line.trim();
        if (/^(\/\/|\*|\/\*|\{\/\*|import )/.test(text)) return [];
        return pattern.test(text) ? [`${path}:${index + 1}: ${text.slice(0, 110)}`] : [];
      })
  );
}

describe("regole della copia di Plane", () => {
  it("every line of Plane taken away has its ATLANTE: mark close by", () => {
    // modifiche.py --verifica looks at the blocks with lines of ours: a line of Plane only taken away, among lines of
    // Plane, is not seen. These are the files where it happens today (git diff -U0 6c16585 HEAD).
    const FILES = [
      "apps/api/plane/license/management/commands/register_instance.py",
      "apps/web/components/home/home-dashboard-widgets.tsx",
      "apps/web/components/issues/issue-detail/sidebar.tsx",
      "apps/web/components/issues/peek-overview/properties.tsx",
      "packages/blocks/src/property-select/date-range-select.tsx",
      "packages/blocks/src/property-select/date-select.tsx",
    ];
    const unmarked = FILES.flatMap((path) => {
      const now = source(path).split("\n");
      const diff = git("diff", "-U0", BASE, "HEAD", "--", path);
      return [...diff.matchAll(/^@@ -\d+(?:,\d+)? \+(\d+),0 @@/gm)].flatMap((hunk) => {
        const after = Number(hunk[1]); // the removed lines were right after this line
        const near = now.slice(Math.max(0, after - 3), after + 3);
        return near.some((line) => line.includes("ATLANTE")) ? [] : [`${path}:${after}`];
      });
    });
    expect(unmarked).toEqual([]);
  });

  it("the invitation page does not wrap Plane's links in a condition", () => {
    // CLAUDE.md of atlante (16 November, 23:40): "non lo si avvolge in una condizione"; the page was changed at 23:44.
    const diff = git("diff", "-U0", BASE, "HEAD", "--", "apps/web/app/(all)/workspace-invitations/page.tsx");
    const removed = diff.split("\n").filter((line) => line.startsWith("-") && !line.startsWith("---"));
    const added = new Set(
      diff
        .split("\n")
        .filter((line) => line.startsWith("+"))
        .map((line) => line.slice(1).trim())
    );
    const moved = removed.filter((line) => line.slice(1).trim().length > 2 && added.has(line.slice(1).trim()));
    expect(moved).toEqual([]);
  });

  it("every file of our interface and of atlante/ starts with our licence note", () => {
    const ours = [
      ...files("apps/web/atlante", /\.(ts|tsx)$/),
      ...files("atlante", /\.(ts|tsx|mjs|py|sh)$/).filter((path) => !path.includes("/node_modules/")),
    ];
    expect(ours.length).toBeGreaterThan(100);
    const missing = ours.filter(
      (path) => !source(path).split("\n").slice(0, 3).join("\n").includes("Copyright (c) 2026 Zeta3. Parte di Atlante")
    );
    expect(missing).toEqual([]);
  });

  it("our new texts are in the translation files, not written in the code", () => {
    // CLAUDE.md of atlante: "I testi nuovi di Atlante stanno sempre nei file di traduzione".
    expect(codeLines(files("apps/web/atlante", /\.(ts|tsx)$/), /\blabel: "[A-ZÀ-Ú][a-zà-ù]+/)).toEqual([]);
  });
});

describe("italiano dove i controlli automatici non guardano", () => {
  // What a new person sees between the invitation and the Home: sign-up, password, Plane's onboarding.
  const FIRST_ACCESS = [
    ...files("apps/web/components/onboarding", /\.tsx$/),
    ...files("apps/web/components/account/auth-forms", /\.tsx$/),
  ];

  it("the first screens of a new person never say Plane", () => {
    expect(codeLines(FIRST_ACCESS, /["'`>][^"'`<]*\bPlane\b(?![./-])/)).toEqual([]);
  });

  it("the first screens of a new person are in Italian", () => {
    // Titles, descriptions and buttons written by Plane in the code, without a translation key: none with English
    // words. (The first version of this check took every sentence with a capital letter, Italian ones too: since 24
    // November the texts are translated in the code, as docs/regole/coerenza.md allows for Plane's texts.)
    const ENGLISH =
      /\b(the|and|your|you|with|for|this|that|create|set|reset|continue|skip|join|invite|sign|enter|what|how|let's|work|profile|role|welcome|get|started)\b/i;
    const texts = codeLines(
      FIRST_ACCESS,
      /(title|description|label|placeholder)="[A-Z][^"]*"|>[A-Z][a-z]+( [a-z']+)+[.?!]?</
    ).filter((line) =>
      [...line.matchAll(/(?:(?:title|description|label|placeholder)="([^"]*)")|>([^<]*)</g)].some((match) =>
        ENGLISH.test(match[1] ?? match[2] ?? "")
      )
    );
    expect(texts).toEqual([]);
  });

  it("no long dash in the texts of the first screens", () => {
    expect(codeLines(FIRST_ACCESS, /—/)).toEqual([]);
  });

  it("the preview of a link to Atlante does not describe Plane nor point to app.plane.so", () => {
    const root = source("apps/web/app/root.tsx");
    expect(root).not.toMatch(/app\.plane\.so|Open-source project management/);
  });

  it("'Plane' is never the author in the history", () => {
    // Plane writes itself as the author of an archive made by its automation (project settings, Automazioni) and
    // of a task arrived from Richieste in arrivo.
    expect(
      codeLines(
        [
          "apps/web/components/issues/issue-detail/issue-activity/activity/actions/archived-at.tsx",
          "apps/web/components/issues/issue-detail/issue-activity/activity/actions/helpers/issue-creator.tsx",
          "apps/web/components/issues/peek-overview/properties.tsx",
          "apps/web/components/common/activity/helper.tsx",
          "apps/web/components/common/activity/user.tsx",
        ],
        /"Plane"/
      )
    ).toEqual([]);
  });

  it("Plane's start date is hidden everywhere, not only in the sheet", () => {
    // docs/regole/coerenza.md:29: Consegna and Pubblicazione, not "Data di inizio"; apps/web/atlante/hidden-features.ts
    // hides the field, but filters, "Ordina per", the properties to show and the column of Tabella still offer it.
    expect(ATLANTE_SHOW_START_DATE).toBe(false);
    const constants = source("packages/constants/src/issue/common.ts");
    const filters = source("apps/web/hooks/work-item-filters/use-work-item-filters-config.tsx");
    const offered = [
      /key: "start_date", titleTranslationKey: "common.order_by.start_date"/.test(constants) && "Ordina per",
      /ISSUE_DISPLAY_PROPERTIES_KEYS[^;]*"start_date"/.test(constants) && "proprietà da mostrare",
      /SPREADSHEET_PROPERTY_LIST[^;]*"start_date"/.test(constants) && "colonna della Tabella",
      /start_date: startDateFilterConfig/.test(filters) && "filtri",
    ].filter(Boolean);
    expect(offered).toEqual([]);
  });

  it("the sorting of Tabella speaks Italian", () => {
    // header-column.tsx shows "<from> → <to>" with these words: "New → Old", "None → Urgent", "Most → Least".
    const titles = [
      ...source("packages/constants/src/issue/common.ts").matchAll(/(?:ascending|descending)OrderTitle: "([^"]+)"/g),
    ].map((match) => match[1]);
    expect(
      titles.filter((title) => /^(New|Old|None|Urgent|Most|Least|Low|High|Z|A)$/.test(title) && title.length > 1)
    ).toEqual([]);
  });

  it('the history says "all\'8" and "all\'11", with the article of the date', () => {
    // docs/decisioni.md, 13 November: "l'8", "l'11", "dall'8", "all'11" with one function for the interface
    // (apps/web/atlante/text.ts, dateArticle). The Storico of the sheet uses Plane's lines for the dates, which write
    // "al " in front of any day: "ha impostato la consegna al 8 nov 2026".
    const lines = [
      "apps/web/components/issues/issue-detail/issue-activity/activity/actions/target_date.tsx",
      "apps/web/components/issues/issue-detail/issue-activity/activity/actions/start_date.tsx",
    ];
    expect(codeLines(lines, /`[^`]* al `/)).toEqual([]);
  });
});
