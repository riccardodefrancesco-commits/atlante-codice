/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR, { mutate } from "swr";
import { atlanteHomeService } from "@/atlante/services/home.service";
import type { TAtlanteSferaView } from "@/atlante/types";

export const sferaViewsKey = (workspaceSlug: string) => ["ATLANTE_SFERA_VIEWS", workspaceSlug];

/** The saved views of the Sfera the person sees (compito 03, pezzo 9): asked only when the person sees the Sfera.
 * Undefined while Atlante answers. */
export function useAtlanteSferaViews(workspaceSlug: string, enabled: boolean): TAtlanteSferaView[] | undefined {
  const { data } = useSWR(
    enabled && workspaceSlug ? sferaViewsKey(workspaceSlug) : null,
    () => atlanteHomeService.getSferaViews(workspaceSlug),
    { revalidateOnFocus: true }
  );
  return data;
}

/** After a view is made, changed or taken away: the menu shows it at once, then asks the server again. */
export function refreshSferaViews(workspaceSlug: string, change?: (views: TAtlanteSferaView[]) => TAtlanteSferaView[]) {
  return mutate<TAtlanteSferaView[]>(sferaViewsKey(workspaceSlug), (views) => (change ? change(views ?? []) : views), {
    revalidate: true,
  });
}

/** The tasks of the Sfera are asked again, whatever "Filtri" are on: after a task is made from outside its page. */
export function refreshSfera() {
  return mutate((key) => Array.isArray(key) && key[0] === "ATLANTE_SFERA");
}
