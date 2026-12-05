/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * Atlante's version, decided by Rick on 21 October 2026 (zeta3-progetti#24); one rule since 10 November 2026, the
 * one of the release plan (docs/specifica/12-piano-delle-release.md in zeta3-progetti):
 * - the second number is the last finished release: it goes up when all the pieces of a release are tried and
 *   merged (0.3.0 on 22 October 2026; 0.4.0, release 0.4 finished on 27 October 2026, written here on 10 November; 0.5.0, release 0.5 finished on
 *   16 November 2026);
 *   while a release is being built the number stays the one of the release before;
 * - the third number goes up with a round of fixes published on a release already finished (0.4.1; 0.5.1, the
 *   cleaning session of the 0.5 merged on 22 November 2026; 0.5.2, the round of fixes of the end of 0.5, merged on
 *   26 November 2026; 0.5.3, the fixes #101-#104 tried on the weekend of 28 November and the kit of the test
 *   server, merged on 27 November 2026; 0.5.4, the fix #115, Italian tab title on the sign-in pages, merged in
 *   December 2026);
 * - "beta" when the team uses it on the test server; 1.0.0 when Asana is switched off.
 * Shown in "Informazioni su Atlante" and in the diagnosis (atlante/script/diagnosi.py reads it here).
 */

export const ATLANTE_VERSION = "0.5.4";
export const ATLANTE_STAGE: "alfa" | "beta" | "" = "alfa";

export const atlanteVersionLabel = () => [ATLANTE_VERSION, ATLANTE_STAGE].filter(Boolean).join(" ");
