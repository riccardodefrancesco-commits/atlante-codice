/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { orderBy } from "lodash-es";
import { action, computed, makeObservable, observable, runInAction } from "mobx";
import { computedFn } from "mobx-utils";
import { AtlanteClientService } from "@/atlante/services/client.service";
import { AtlanteProjectService } from "@/atlante/services/project.service";
import type { TAtlanteClient, TAtlanteClientFormData } from "@/atlante/types";

export interface IAtlanteClientStore {
  clientMap: Record<string, TAtlanteClient>;
  projectClientMap: Record<string, string>;
  fetchedWorkspaceSlug: string | null;
  activeClients: TAtlanteClient[];
  archivedClients: TAtlanteClient[];
  getClientById: (clientId: string | null | undefined) => TAtlanteClient | undefined;
  getProjectClientId: (projectId: string | null | undefined) => string | undefined;
  getClientProjectIds: (clientId: string) => string[];
  fetchClients: (workspaceSlug: string) => Promise<void>;
  /** For a guest, who does not see the list of the clients: only the clients of their projects, from the list of
   * projects, for the squares of the menu and the labels (prova del pezzo 6). */
  fetchClientsOfMyProjects: (workspaceSlug: string) => Promise<void>;
  createClient: (workspaceSlug: string, data: Partial<TAtlanteClientFormData>) => Promise<TAtlanteClient>;
  updateClient: (
    workspaceSlug: string,
    clientId: string,
    data: Partial<TAtlanteClientFormData>
  ) => Promise<TAtlanteClient>;
  archiveClient: (workspaceSlug: string, clientId: string) => Promise<void>;
  restoreClient: (workspaceSlug: string, clientId: string) => Promise<void>;
  setProjectClient: (workspaceSlug: string, projectId: string, clientId: string | null) => Promise<void>;
  /** The logo and the symbol in use, after a change (pezzo 6). */
  setClientImages: (clientId: string, images: NonNullable<TAtlanteClient["images"]>) => void;
  reset: () => void;
}

const byName = (clients: TAtlanteClient[]) => orderBy(clients, (client) => client.name.toLocaleLowerCase("it"));

/** The clients of the current workspace and the "project -> client" map, kept in memory.
 * Changes show at once and go back as they were if the server refuses them. */
export class AtlanteClientStore implements IAtlanteClientStore {
  clientMap: Record<string, TAtlanteClient> = {};
  projectClientMap: Record<string, string> = {};
  fetchedWorkspaceSlug: string | null = null;
  clientService: AtlanteClientService;
  projectService: AtlanteProjectService;

  constructor(
    clientService: AtlanteClientService = new AtlanteClientService(),
    projectService: AtlanteProjectService = new AtlanteProjectService()
  ) {
    makeObservable(this, {
      clientMap: observable,
      projectClientMap: observable,
      fetchedWorkspaceSlug: observable.ref,
      activeClients: computed,
      archivedClients: computed,
      fetchClients: action,
      fetchClientsOfMyProjects: action,
      createClient: action,
      updateClient: action,
      archiveClient: action,
      restoreClient: action,
      setProjectClient: action,
      setClientImages: action,
      reset: action,
    });
    this.clientService = clientService;
    this.projectService = projectService;
  }

  /** Clients not archived, by name: the ones offered as choices. */
  get activeClients() {
    return byName(Object.values(this.clientMap).filter((client) => !client.archived_at));
  }

  get archivedClients() {
    return byName(Object.values(this.clientMap).filter((client) => !!client.archived_at));
  }

  getClientById = computedFn((clientId: string | null | undefined) =>
    clientId ? this.clientMap[clientId] : undefined
  );

  getProjectClientId = computedFn((projectId: string | null | undefined) =>
    projectId ? this.projectClientMap[projectId] : undefined
  );

  getClientProjectIds = computedFn((clientId: string) =>
    Object.entries(this.projectClientMap)
      .filter(([, linkedClientId]) => linkedClientId === clientId)
      .map(([projectId]) => projectId)
  );

  fetchClients = async (workspaceSlug: string) => {
    const [clients, links] = await Promise.all([
      this.clientService.getClients(workspaceSlug),
      this.clientService.getProjectClients(workspaceSlug),
    ]);
    runInAction(() => {
      this.clientMap = Object.fromEntries(clients.map((client) => [client.id, client]));
      this.projectClientMap = Object.fromEntries(links.map((link) => [link.project_id, link.client_id]));
      this.fetchedWorkspaceSlug = workspaceSlug;
    });
  };

  fetchClientsOfMyProjects = async (workspaceSlug: string) => {
    const rows = await this.projectService.getProjectsList(workspaceSlug);
    runInAction(() => {
      const clients: Record<string, TAtlanteClient> = {};
      const links: Record<string, string> = {};
      for (const { id, client } of rows) {
        if (!client) continue;
        // Only what the squares and the labels need: the guest gets nothing else of the client.
        clients[client.id] = {
          ...client,
          internal_contact: null,
          email: "",
          website: "",
          internal_notes: "",
          included_revisions: 0,
          archived_at: null,
          created_at: "",
          updated_at: "",
        };
        links[id] = client.id;
      }
      this.clientMap = clients;
      this.projectClientMap = links;
      this.fetchedWorkspaceSlug = workspaceSlug;
    });
  };

  createClient = async (workspaceSlug: string, data: Partial<TAtlanteClientFormData>) => {
    const created = await this.clientService.createClient(workspaceSlug, data);
    const client = { project_count: 0, open_issues: 0, overdue_issues: 0, ...created };
    runInAction(() => {
      this.clientMap[client.id] = client;
    });
    return client;
  };

  setClientImages = (clientId: string, images: NonNullable<TAtlanteClient["images"]>) => {
    const client = this.clientMap[clientId];
    if (client) this.clientMap[clientId] = { ...client, images };
  };

  /** The server answers without the numbers (projects, open items): the ones in memory stay. */
  private keepNumbers(clientId: string, saved: TAtlanteClient) {
    this.clientMap[clientId] = { ...this.clientMap[clientId], ...saved };
  }

  private async changeAndRollBack(
    clientId: string,
    change: Partial<TAtlanteClient>,
    save: () => Promise<TAtlanteClient>
  ) {
    const before = this.clientMap[clientId];
    if (!before) throw new Error("Cliente non trovato.");
    runInAction(() => {
      this.clientMap[clientId] = { ...before, ...change };
    });
    try {
      const saved = await save();
      runInAction(() => this.keepNumbers(clientId, saved));
      return this.clientMap[clientId];
    } catch (error) {
      runInAction(() => {
        this.clientMap[clientId] = before;
      });
      throw error;
    }
  }

  updateClient = async (workspaceSlug: string, clientId: string, data: Partial<TAtlanteClientFormData>) =>
    this.changeAndRollBack(clientId, data, () => this.clientService.updateClient(workspaceSlug, clientId, data));

  archiveClient = async (workspaceSlug: string, clientId: string) => {
    await this.changeAndRollBack(clientId, { archived_at: new Date().toISOString() }, () =>
      this.clientService.archiveClient(workspaceSlug, clientId)
    );
  };

  restoreClient = async (workspaceSlug: string, clientId: string) => {
    await this.changeAndRollBack(clientId, { archived_at: null }, () =>
      this.clientService.restoreClient(workspaceSlug, clientId)
    );
  };

  /** Links a project to a client (or unlinks it with null). Its work items follow the client. */
  setProjectClient = async (workspaceSlug: string, projectId: string, clientId: string | null) => {
    const before = this.projectClientMap[projectId];
    runInAction(() => {
      if (clientId) this.projectClientMap[projectId] = clientId;
      else delete this.projectClientMap[projectId];
    });
    try {
      await this.clientService.setProjectClient(workspaceSlug, projectId, clientId);
    } catch (error) {
      runInAction(() => {
        if (before) this.projectClientMap[projectId] = before;
        else delete this.projectClientMap[projectId];
      });
      throw error;
    }
  };

  reset = () => {
    this.clientMap = {};
    this.projectClientMap = {};
    this.fetchedWorkspaceSlug = null;
  };
}
