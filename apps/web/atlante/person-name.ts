/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

type TPerson = { first_name?: string | null; last_name?: string | null; display_name?: string | null };

/** The full name ("Bruno Prova"); the short name of the profile only when first and last name are empty (#21). */
export function personName(person: TPerson | undefined | null): string {
  if (!person) return "";
  const full = [person.first_name, person.last_name]
    .map((part) => part?.trim())
    .filter(Boolean)
    .join(" ");
  return full || person.display_name || "";
}

/** The name that gives the color of a person's photo, the same everywhere (second test of the pezzo 5): the full
 * name, as `personName`. Plane's places gave it the short name of the profile ("virginia"), the sheet the first name. */
export function avatarName(person: TPerson | undefined | null): string {
  return personName(person);
}

/** One initial on the photo, as in the designs ("V", not "VP"). */
export function personInitial(name: string | undefined | null): string | undefined {
  return name?.trim().charAt(0).toUpperCase() || undefined;
}
