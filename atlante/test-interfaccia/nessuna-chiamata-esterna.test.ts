/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The interface never calls other servers by itself (CLAUDE.md of atlante, "Sicurezza e privacy"): no tracker, no
 * script or image loaded from outside, no request to an absolute address, and the libraries that would fetch from a
 * public CDN by default (the emoji picker, frimousse) get Atlante's own copy. The server side is checked by
 * apps/api/plane/atlante/tests/test_nessuna_chiamata_esterna.py. Point 28 of the rules reviewer (9 November 2026).
 */

import { existsSync, readFileSync, readdirSync, statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));

/** Every source file of the interfaces and of the shared packages, but libraries, tests and examples. */
function sources(folder: string): string[] {
  return readdirSync(`${ROOT}${folder}`).flatMap((name) => {
    const path = `${folder}/${name}`;
    if (["node_modules", "dist", "build", "tests", "test", "__tests__"].includes(name) || name.startsWith("."))
      return [];
    if (statSync(`${ROOT}${path}`).isDirectory()) return sources(path);
    return /\.tsx?$/.test(name) && !/\.(test|spec|stories)\.tsx?$/.test(name) ? [path] : [];
  });
}

const PACKAGES = readdirSync(`${ROOT}packages`)
  .filter((name) => statSync(`${ROOT}packages/${name}/src`, { throwIfNoEntry: false })?.isDirectory())
  .map((name) => `packages/${name}/src`);
const FILES = ["apps/web", "apps/space", "apps/admin", ...PACKAGES].flatMap(sources);

/** Lines of the interface code that match, as "file:line: text". */
const find = (pattern: RegExp) =>
  FILES.flatMap((path) =>
    readFileSync(`${ROOT}${path}`, "utf8")
      .split("\n")
      .flatMap((line, index) => (pattern.test(line) ? [`${path}:${index + 1}: ${line.trim().slice(0, 120)}`] : []))
  );

describe("nessuna chiamata esterna dall'interfaccia", () => {
  it("reads the interface code", () => {
    expect(FILES.length).toBeGreaterThan(1000);
  });

  it("has no tracker or analytics service", () => {
    expect(
      find(
        /posthog|sentry\.io|@sentry\/|intercom|googletagmanager|google-analytics|plausible\.io|telemetry\.plane\.so/i
      )
    ).toEqual([]);
  });

  it("loads nothing from an absolute address by itself", () => {
    // A request, a socket, a script or an image to http(s)://... written in the code: the interface talks only to
    // Atlante's own server, with relative addresses or the ones of the .env.
    expect(
      find(
        /(fetch\(|axios\.(get|post|put|patch|delete)\(|new WebSocket\(|sendBeacon\(|<script|<img[^>]*src=)\s*["'`]https?:\/\//
      )
    ).toEqual([]);
  });

  it("gives the emoji picker the emoji data of Atlante, never the one of cdn.jsdelivr.net", () => {
    // frimousse reads https://cdn.jsdelivr.net/npm/emojibase-data@... unless emojibaseUrl says otherwise (security
    // reviewer, sessione di pulizia della 0.5).
    const roots = FILES.filter((path) => readFileSync(`${ROOT}${path}`, "utf8").includes("<EmojiPicker.Root"));
    expect(roots.length).toBeGreaterThan(0);
    for (const path of roots) {
      const text = readFileSync(`${ROOT}${path}`, "utf8");
      expect(text, path).toMatch(/emojibaseUrl="\/atlante\/emojibase"/);
      expect(text, path).toMatch(/locale="it"/);
    }
    expect(existsSync(`${ROOT}apps/web/public/atlante/emojibase/it/data.json`)).toBe(true);
    expect(existsSync(`${ROOT}apps/web/public/atlante/emojibase/it/messages.json`)).toBe(true);
  });
});
