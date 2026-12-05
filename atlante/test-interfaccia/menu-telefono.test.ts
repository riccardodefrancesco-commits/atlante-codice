/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * zeta3-progetti#80: on the phone the left menu always starts closed (riprova of the pulizia 0.5, segnalazione 1);
 * on the computer it starts as it was left. Below 768 px it is above the page, also in a narrow window of a computer
 * (segnalazione 2), and a touch outside closes it (Rick, 17 November).
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { PHONE_WIDTH, sidebarCollapsedAtStart } from "@/atlante/phone-menu";

describe("menu a sinistra all'apertura", () => {
  it("starts closed on the phone, also when it was left open", () => {
    expect(sidebarCollapsedAtStart("false", 390)).toBe(true);
    expect(sidebarCollapsedAtStart("true", 390)).toBe(true);
    expect(sidebarCollapsedAtStart(null, 390)).toBe(true);
    expect(sidebarCollapsedAtStart("false", PHONE_WIDTH - 1)).toBe(true);
  });

  it("starts as it was left on the computer", () => {
    expect(sidebarCollapsedAtStart("false", 1440)).toBe(false);
    expect(sidebarCollapsedAtStart("true", 1440)).toBe(true);
    expect(sidebarCollapsedAtStart("false", PHONE_WIDTH)).toBe(false);
    expect(sidebarCollapsedAtStart(null, 1440)).toBeUndefined();
  });
});

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const read = (path: string) => readFileSync(`${ROOT}${path}`, "utf8");

describe("menu a sinistra sotto i 768 px", () => {
  it("is above the page, not only when the browser says it is a phone", () => {
    expect(read("apps/web/components/sidebar/resizable-sidebar.tsx")).toContain(
      'isMobile ? "absolute" : "max-md:absolute"'
    );
  });

  it("closes with a touch outside it, on the veil over the page", () => {
    const veil = read("apps/web/atlante/components/phone-top-bar.tsx");
    expect(veil).toMatch(/AtlantePhoneMenuBackdrop[\s\S]*md:hidden[\s\S]*toggleSidebar\(true\)/);
    expect(read("apps/web/app/(all)/[workspaceSlug]/(projects)/_sidebar.tsx")).toContain(
      "<AtlantePhoneMenuBackdrop />"
    );
  });
});

describe("filtri veloci sotto i 768 px", () => {
  it("are rows from the left, the whole width; on the computer as before", () => {
    const filters = read("apps/web/atlante/components/sfera/filters.tsx");
    expect(filters).toContain("max-md:w-full max-md:justify-start");
    expect(filters).toContain('align === "end" ? "md:justify-end" : "justify-start"');
  });
});
