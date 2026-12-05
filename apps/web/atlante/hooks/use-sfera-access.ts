/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR from "swr";
import { atlanteHomeService } from "@/atlante/services/home.service";

/** Whether the person sees the Sfera di cristallo: admin of the workspace or project manager in at least one project
 * (compito 03, pezzo 4). Asked once per workspace; undefined while Atlante answers. */
export function useAtlanteSferaAccess(workspaceSlug: string | undefined): boolean | undefined {
  const { data } = useSWR(
    workspaceSlug ? ["ATLANTE_SFERA_ACCESS", workspaceSlug] : null,
    () => atlanteHomeService.getSferaAccess(workspaceSlug ?? ""),
    { revalidateOnFocus: false }
  );
  return data?.vede;
}
