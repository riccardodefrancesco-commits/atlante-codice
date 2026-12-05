/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The PDF of a Page (controllo del lunedì 23 novembre, segnalazione B): the colors of the editor are references to
 * the theme, var(--editor-colors-...), that the PDF maker cannot read: a colored cell came out black and its text
 * could not be read, a colored word came out without color. The PDF is a white page: the colors of the light theme.
 */

import { colorsForPdf } from "@/atlante/pdf-colors";

describe("colors of a Page in the PDF", () => {
  it("a colored cell gets the color of the light theme, not black", () => {
    const html = '<td colspan="1" style="background-color: var(--editor-colors-green-background);"><p>cella</p></td>';
    expect(colorsForPdf(html)).toBe('<td colspan="1" style="background-color: #c3f0de;"><p>cella</p></td>');
  });

  it("the text color of a cell too", () => {
    expect(colorsForPdf('<td style="color: var(--editor-colors-peach-text);">x</td>')).toBe(
      '<td style="color: #ff5b59;">x</td>'
    );
  });

  it("a word colored with the palette gets its colors", () => {
    const html = '<span data-text-color="peach" data-background-color="green">lunedì</span>';
    expect(colorsForPdf(html)).toBe(
      '<span data-text-color="peach" data-background-color="green" style="color: #ff5b59; background-color: #c3f0de;">lunedì</span>'
    );
  });

  it("a word with a color outside the palette keeps its own", () => {
    const html = '<span data-text-color="#123456" style="color: #123456">parola</span>';
    expect(colorsForPdf(html)).toBe(html);
  });

  it("a reference the PDF cannot read is left out instead of becoming black", () => {
    expect(colorsForPdf('<td style="background-color: var(--something-else); color: #000000;">x</td>')).toBe(
      '<td style="color: #000000;">x</td>'
    );
  });

  it("a Page without colors does not change", () => {
    const html =
      '<h1 class="page-title">Titolo</h1><p class="editor-paragraph-block">Riga <a href="https://www.zeta3.it">link</a></p>';
    expect(colorsForPdf(html)).toBe(html);
  });

  it("a tag with a value that is not clean is left as it is, never split into another tag", () => {
    // revisore di sicurezza, 24 novembre: a document written by hand, read by an old browser
    const html =
      '<span data-text-color="peach" data-background-color="x><img src=https://esterno.example/p.png>">t</span>';
    expect(colorsForPdf(html)).toBe(html);
  });
});
