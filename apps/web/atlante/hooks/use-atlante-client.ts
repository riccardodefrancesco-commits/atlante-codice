/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useContext } from "react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { EUserPermissions } from "@plane/constants";
import { useUserPermissions } from "@/hooks/store/user";
import type { IAtlanteClientStore } from "@/atlante/store/client.store";
import { StoreContext } from "@/lib/store-context";

export const useAtlanteClient = (): IAtlanteClientStore => {
  const context = useContext(StoreContext);
  if (context === undefined) throw new Error("useAtlanteClient must be used within StoreProvider");
  return context.atlanteClient;
};

/** Loads the clients of the current workspace once (SWR shares the request).
 * Used by every component that shows a client, so the data is there on any page.
 * A guest of the workspace does not see the clients: for them only the clients of their projects, so the squares of
 * the menu have the symbol or the initial (prova del pezzo 6). */
export const useAtlanteClientsLoader = () => {
  const { workspaceSlug } = useParams();
  const { fetchClients, fetchClientsOfMyProjects } = useAtlanteClient();
  const { getWorkspaceRoleByWorkspaceSlug } = useUserPermissions();
  const slug = workspaceSlug?.toString();
  const role = slug ? getWorkspaceRoleByWorkspaceSlug(slug) : undefined;
  const guest = role !== undefined && role < EUserPermissions.MEMBER;
  // The fetcher returns a value: with no data SWR would ask the server again at every mount
  // (every badge on screen). It waits for the role, so a guest never asks for what the server refuses.
  useSWR(
    slug && role !== undefined ? `ATLANTE_CLIENTS_${guest ? "GUEST_" : ""}${slug}` : null,
    slug ? () => (guest ? fetchClientsOfMyProjects(slug) : fetchClients(slug)).then(() => slug) : null,
    { revalidateIfStale: false, revalidateOnFocus: false }
  );
};
