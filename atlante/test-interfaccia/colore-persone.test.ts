/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The color of a person's photo (second test of the pezzo 5): Virginia was blue in the menu of a mention and red in
 * the sheet. The color comes from the name given to the photo, so every photo gets the full name and one initial.
 */

import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { avatarName, personInitial, personName } from "@/atlante/person-name";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const PLACES = ["apps/web/atlante", "apps/web/components", "apps/web/hooks", "packages/blocks/src"];
// Plane's screens Atlante hides (docs/specifica/10-funzioni-di-plane.md in zeta3-progetti): their photos keep Plane's
// short name until a piece shows them again.
const HIDDEN = [
  "apps/web/components/analytics/",
  "apps/web/components/cycles/",
  "apps/web/components/home/widgets/",
  "apps/web/components/inbox/",
  "apps/web/components/modules/",
  "apps/web/components/onboarding/",
  "apps/web/components/pages/",
  "apps/web/components/workspace-notifications/",
];

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (name === "node_modules" || name === "build") return [];
    if (statSync(path).isDirectory()) return sources(path);
    return path.endsWith(".tsx") ? [path] : [];
  });
}

describe("the color of a person's photo", () => {
  const virginia = { first_name: "Virginia", last_name: "Prova", display_name: "virginia" };

  it("comes from the full name, with one initial", () => {
    expect(avatarName(virginia)).toBe("Virginia Prova");
    expect(avatarName(virginia)).toBe(personName(virginia));
    expect(personInitial(avatarName(virginia))).toBe("V");
    expect(personInitial("")).toBeUndefined();
    expect(avatarName(undefined)).toBe("");
  });

  it("is the same in every place Atlante shows: no photo takes Plane's short name", () => {
    const wrong = PLACES.flatMap((place) => sources(join(ROOT, place)))
      .map((path) => relative(ROOT, path))
      .filter((path) => !HIDDEN.some((hidden) => path.startsWith(hidden)))
      .filter((path) =>
        [...readFileSync(join(ROOT, path), "utf8").matchAll(/<Avatar\b[\s\S]*?\/>/g)].some((avatar) =>
          /alt=\{\s*[\w?.]*display_name\b/.test(avatar[0])
        )
      );
    expect(wrong).toEqual([]);
  });
});
