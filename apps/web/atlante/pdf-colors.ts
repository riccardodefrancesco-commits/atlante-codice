/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The colors of a Page in its PDF. The editor writes them as references to the theme, var(--editor-colors-...),
 * or only as the name of the palette (data-text-color="peach"): the browser reads both, the PDF maker does not
 * (a colored cell came out black, a colored word without color). The PDF is a white page, so the references
 * become the colors of the light theme, the ones of packages/editor/src/styles/variables.css.
 */

const TEXT: Record<string, string> = {
  gray: "#5c5e63",
  peach: "#ff5b59",
  pink: "#f65385",
  orange: "#fd9038",
  green: "#0fc27b",
  "light-blue": "#17bee9",
  "dark-blue": "#266df0",
  purple: "#9162f9",
};

const BACKGROUND: Record<string, string> = {
  gray: "#d6d6d8",
  peach: "#ffd5d7",
  pink: "#fdd4e3",
  orange: "#ffe3cd",
  green: "#c3f0de",
  "light-blue": "#c5eff9",
  "dark-blue": "#c9dafb",
  purple: "#e3d8fd",
};

const CLEAN_ATTRIBUTES = /^(?:\s+[\w-]+(?:="[^"<>]*")?)*\s*$/;
const THEME_REFERENCE = /var\(--editor-colors-([a-z-]+?)-(text|background)\)/g;
// what is left after that: a reference the PDF cannot read, and so a black cell
const UNREADABLE = /\s*(?:background-)?color:\s*var\([^)]*\);?/g;

const paletteStyle = (attributes: string): string => {
  const text = TEXT[/data-text-color="([a-z-]+)"/.exec(attributes)?.[1] ?? ""];
  const background = BACKGROUND[/data-background-color="([a-z-]+)"/.exec(attributes)?.[1] ?? ""];
  return [text && `color: ${text};`, background && `background-color: ${background};`].filter(Boolean).join(" ");
};

export function colorsForPdf(html: string): string {
  return html
    .replace(
      THEME_REFERENCE,
      (reference: string, name: string, kind: string) => (kind === "text" ? TEXT : BACKGROUND)[name] ?? reference
    )
    .replace(/<span\b([^>]*)>/g, (tag: string, attributes: string) => {
      // only a clean tag, every value in quotes without < or >: anything else is left as it is, never split
      if (!CLEAN_ATTRIBUTES.test(attributes)) return tag;
      // a color outside the palette already has its own style
      if (/\sstyle="/.test(attributes)) return tag;
      const style = paletteStyle(attributes);
      return style ? `<span${attributes} style="${style}">` : tag;
    })
    .replace(/style="([^"]*)"/g, (whole: string, style: string) => {
      const readable = style.replace(UNREADABLE, "").trim();
      return readable === style.trim() ? whole : `style="${readable}"`;
    });
}
