/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Faust grande (compito 03, pezzo 7; docs/proposta-chiudere-e-duplicare.md, "Faust grande" and controls 11 and 12):
 * he must not slow Atlante down. Every frame comes from the time, the run lasts 2 seconds, nothing but transform and
 * opacity changes, no libraries.
 */

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { confettoAt, FAUST_DURATION, FAUST_PIXELS, faustPose, makeConfetti, ZETA3_COLORS } from "@/atlante/faust";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const path = { u: 14, from: -70, stop: 900, to: 1468 };

describe("Faust grande", () => {
  it("is six squares, four by three, with the head up on the right", () => {
    expect(FAUST_PIXELS).toHaveLength(6);
    expect(Math.max(...FAUST_PIXELS.map(([x]) => x))).toBe(3);
    expect(Math.max(...FAUST_PIXELS.map(([, y]) => y))).toBe(2);
    expect(FAUST_PIXELS[0]).toEqual([3, 0]);
  });

  it("runs in from the left, stops before the notice, jumps 84 px and runs off to the right", () => {
    expect(faustPose(0, path).x).toBe(path.from);
    expect(faustPose(700, path).x).toBe(path.stop);
    // The top of the jump is in the middle of its 420 ms.
    expect(faustPose(1030, path).y).toBeCloseTo(-84, 0);
    expect(faustPose(1340, path).x).toBe(path.stop);
    expect(faustPose(1999, path).x).toBeGreaterThan(1400);
    // Slowing down: the second half of the way in takes more than half the time.
    expect(faustPose(350, path).x).toBeGreaterThan((path.from + path.stop) / 2);
  });

  it("gives the same frame for the same moment: no jerks, whatever the speed of the computer", () => {
    for (const t of [0, 133, 701, 999, 1460, 1800]) expect(faustPose(t, path)).toEqual(faustPose(t, path));
  });

  it("throws twenty confetti in Zeta3's colors, from 7 to 11 px, gone before the 2 seconds", () => {
    const confetti = makeConfetti();
    expect(confetti).toHaveLength(20);
    expect(new Set(confetti.map((c) => c.color))).toEqual(new Set(ZETA3_COLORS));
    expect(Math.min(...confetti.map((c) => c.side))).toBe(7);
    expect(Math.max(...confetti.map((c) => c.side))).toBe(11);
    // They start at 860 ms: at the end of the run they are already invisible.
    for (const c of confetti) expect(confettoAt(c, FAUST_DURATION - 860).o).toBe(0);
    expect(FAUST_DURATION).toBe(2000);
  });

  it("moves only with transform and opacity, without libraries, and leaves when the tab is not in front", () => {
    const code = readFileSync(`${ROOT}apps/web/atlante/faust.ts`, "utf8");
    expect(code).not.toMatch(/^import /m);
    // Inside the frame, only transform and opacity are written.
    const frame = code.slice(
      code.indexOf("const draw = "),
      code.indexOf("frame = requestAnimationFrame(draw);\n  return")
    );
    const written = [...frame.matchAll(/\.style\.(\w+)\s*=/g)].map((m) => m[1]);
    expect(new Set(written)).toEqual(new Set(["transform", "opacity"]));
    expect(code).toContain('document.visibilityState !== "visible"');
    expect(code).toContain("prefers-reduced-motion: reduce");
    expect(code).toContain("layer.remove()");
  });
});
