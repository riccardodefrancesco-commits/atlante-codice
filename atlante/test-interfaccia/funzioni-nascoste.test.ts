/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Plane's entries that Atlante hides in the menus of a project (Rick, 16 November 2026): "Pubblica progetto" is in no
 * menu. And "Archivi", checked with the glossary on the same day: it is the name of a page, never of an action.
 */

import { readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { ATLANTE_SHOW_PUBLISH_PROJECT } from "@/atlante/hidden-features";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

/** Every source file of the interface, but the libraries. */
function sources(folder: string): string[] {
  return readdirSync(`${ROOT}${folder}`).flatMap((name) => {
    const path = `${folder}/${name}`;
    if (name === "node_modules" || name.startsWith(".")) return [];
    if (statSync(`${ROOT}${path}`).isDirectory()) return sources(path);
    return /\.tsx?$/.test(name) ? [path] : [];
  });
}

const WEB = sources("apps/web");
const using = (text: string) => WEB.filter((path) => read(path).includes(text));

describe('"Pubblica progetto" è nascosta in tutti i menu', () => {
  it("la funzione è spenta", () => {
    expect(ATLANTE_SHOW_PUBLISH_PROJECT).toBe(false);
  });

  it("ogni menu che ha la voce la mostra solo se la funzione è accesa", () => {
    const menus = using('t("publish_project")');
    // The menu of the project in the side bar and the one next to the name of the project.
    expect(menus.toSorted()).toEqual([
      "apps/web/components/navigation/project-actions-menu.tsx",
      "apps/web/components/workspace/sidebar/projects-list-item.tsx",
    ]);
    for (const path of menus) {
      const source = read(path);
      const entry = source.indexOf('t("publish_project")');
      // The condition that opens the entry, just before it.
      const condition = source.lastIndexOf("{ATLANTE_SHOW_PUBLISH_PROJECT && isAdmin && (", entry);
      expect(condition, path).toBeGreaterThan(-1);
      expect(source.slice(condition, entry), path).not.toContain("</MenuItem>");
      expect(source.slice(condition, entry).split("<MenuItem").length, path).toBe(2);
    }
  });

  it("la finestra della pubblicazione si apre solo da quelle due voci", () => {
    const openers = WEB.filter((path) => /setPublishModal\(true\)|handlePublishModal\(true\)/.test(read(path)));
    expect(openers.toSorted()).toEqual([
      "apps/web/components/navigation/tab-navigation-root.tsx",
      "apps/web/components/workspace/sidebar/projects-list-item.tsx",
    ]);
    // In the bar of the project the window opens from the menu above, which has the entry hidden.
    expect(read("apps/web/components/navigation/tab-navigation-root.tsx")).toContain(
      "onPublishModal={() => handlePublishModal(true)}"
    );
  });
});

describe('"Archivi" è una pagina, "Archivia" è l\'azione (glossario)', () => {
  const italian = JSON.parse(read("packages/i18n/src/locales/it/common.json"));

  it("le due parole restano distinte", () => {
    expect(italian.archives).toBe("Archivi");
    expect(italian.archive).toBe("Archivia");
  });

  it('ogni voce "Archivi" porta alla pagina degli archiviati, non archivia niente', () => {
    const menus = using('t("archives")');
    expect(menus.length).toBeGreaterThanOrEqual(3);
    for (const path of menus) {
      const source = read(path);
      for (let at = source.indexOf('t("archives")'); at > -1; at = source.indexOf('t("archives")', at + 1)) {
        // The entry and what its click does, right after the label.
        const click = source.slice(at + 't("archives")'.length, at + 400);
        expect(click, path).toMatch(/(router\.push|navigate)\(`[^`]*\/archives/);
        expect(click.split("/>")[0], path).not.toMatch(/archiveProject|archiveIssue|handleArchive/);
      }
    }
  });
});

describe("I link ai posti di Plane (revisore delle regole, fine 0.5, punto 7)", () => {
  it("si riconoscono senza avvolgere i blocchi di Plane in una condizione", async () => {
    const { ATLANTE_SHOW_PLANE_LINKS, isPlaneLink } = await import("@/atlante/hidden-features");
    expect(ATLANTE_SHOW_PLANE_LINKS).toBe(false);
    expect(isPlaneLink("https://github.com/makeplane")).toBe(true);
    expect(isPlaneLink("https://forum.plane.so")).toBe(true);
    expect(isPlaneLink("/")).toBe(false);
    expect(isPlaneLink(undefined)).toBe(false);
  });
});
