/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Security reviewer, fine 0.5, point 9: the PDF of a Page never opens an image address written in the page (it
 * could be a service of the internal network). Only Atlante's files, resolved by the service, or data: images.
 */

import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { renderPlaneDocToPdfBuffer } from "@/lib/pdf";
import type { TipTapDocument } from "@/lib/pdf";

let visits = 0;
const server = createServer((_request, response) => {
  visits += 1;
  response.writeHead(404).end();
});
let address = "";

beforeAll(async () => {
  await new Promise<void>((done) => server.listen(0, "127.0.0.1", done));
  address = `http://127.0.0.1:${(server.address() as AddressInfo).port}/x.png`;
});
afterAll(() => new Promise<void>((done) => server.close(() => done())));

describe("Immagini con un indirizzo scritto nella Pagina", () => {
  it("il server delle Pagine non le apre: né image né imageComponent", async () => {
    const doc: TipTapDocument = {
      type: "doc",
      content: [
        { type: "image", attrs: { src: address } },
        { type: "imageComponent", attrs: { src: address } },
        { type: "paragraph", content: [{ type: "text", text: "Testo dopo le immagini" }] },
      ],
    };
    const buffer = await renderPlaneDocToPdfBuffer(doc, { metadata: { resolvedImageUrls: { [address]: address } } });
    expect(buffer.length).toBeGreaterThan(0);
    expect(visits).toBe(0);
  });
});
