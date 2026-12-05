/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";
import type {
  TAtlanteClient,
  TAtlanteClientFormData,
  TAtlanteClientIssues,
  TAtlanteClientProject,
  TAtlanteIssueClient,
  TAtlanteProjectClient,
} from "@/atlante/types";

/** Talks to Atlante's own endpoints, under /api/atlante/. */
export class AtlanteClientService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private base(workspaceSlug: string) {
    return `/api/atlante/workspaces/${workspaceSlug}`;
  }

  private async unwrap<T>(call: Promise<{ data: T }>): Promise<T> {
    return call
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** All the clients, archived ones too: work items of an archived client keep their label. */
  async getClients(workspaceSlug: string): Promise<TAtlanteClient[]> {
    return this.unwrap(this.get(`${this.base(workspaceSlug)}/clients/`, { params: { archived: "all" } }));
  }

  async getProjectClients(workspaceSlug: string): Promise<TAtlanteProjectClient[]> {
    return this.unwrap(this.get(`${this.base(workspaceSlug)}/project-clients/`));
  }

  async createClient(workspaceSlug: string, data: Partial<TAtlanteClientFormData>): Promise<TAtlanteClient> {
    return this.unwrap(this.post(`${this.base(workspaceSlug)}/clients/`, data));
  }

  async updateClient(
    workspaceSlug: string,
    clientId: string,
    data: Partial<TAtlanteClientFormData>
  ): Promise<TAtlanteClient> {
    return this.unwrap(this.patch(`${this.base(workspaceSlug)}/clients/${clientId}/`, data));
  }

  /** A new logo or symbol (pezzo 6): PNG, JPEG, WebP or SVG up to 1 MB. The answer: the versions in use. */
  async putClientImage(
    workspaceSlug: string,
    clientId: string,
    kind: "logo" | "simbolo",
    file: Blob,
    name: string
  ): Promise<{ immagini: NonNullable<TAtlanteClient["images"]> }> {
    const form = new FormData();
    form.append("file", file, name);
    return this.unwrap(
      this.put(`${this.base(workspaceSlug)}/clients/${clientId}/immagini/${kind}/`, form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
    );
  }

  /** "Togli": the image is put aside, never deleted. */
  async removeClientImage(
    workspaceSlug: string,
    clientId: string,
    kind: "logo" | "simbolo"
  ): Promise<{ immagini: NonNullable<TAtlanteClient["images"]> }> {
    return this.unwrap(this.delete(`${this.base(workspaceSlug)}/clients/${clientId}/immagini/${kind}/`));
  }

  /** The image as a file, to cut the symbol out of the logo. */
  async getClientImage(workspaceSlug: string, clientId: string, kind: "logo" | "simbolo", version: string) {
    return this.unwrap<Blob>(
      this.get(
        `${this.base(workspaceSlug)}/clients/${clientId}/immagini/${kind}/`,
        { v: version },
        { responseType: "blob" }
      )
    );
  }

  async archiveClient(workspaceSlug: string, clientId: string): Promise<TAtlanteClient> {
    return this.unwrap(this.post(`${this.base(workspaceSlug)}/clients/${clientId}/archive/`));
  }

  async restoreClient(workspaceSlug: string, clientId: string): Promise<TAtlanteClient> {
    return this.unwrap(this.post(`${this.base(workspaceSlug)}/clients/${clientId}/restore/`));
  }

  async getClientProjects(workspaceSlug: string, clientId: string): Promise<TAtlanteClientProject[]> {
    return this.unwrap(this.get(`${this.base(workspaceSlug)}/clients/${clientId}/projects/`));
  }

  async getClientIssues(workspaceSlug: string, clientId: string): Promise<TAtlanteClientIssues> {
    return this.unwrap(this.get(`${this.base(workspaceSlug)}/clients/${clientId}/issues/`));
  }

  /** The effective client of a work item, where it comes from and whether it can be changed. */
  async getIssueClient(workspaceSlug: string, projectId: string, issueId: string): Promise<TAtlanteIssueClient> {
    return this.unwrap(this.get(`${this.base(workspaceSlug)}/projects/${projectId}/issues/${issueId}/client/`));
  }

  /** Sets the own client of a work item (only in projects without a client), or removes it with null. */
  async setIssueClient(
    workspaceSlug: string,
    projectId: string,
    issueId: string,
    clientId: string | null
  ): Promise<{ issue_id: string; client_id: string | null }> {
    return this.unwrap(
      this.put(`${this.base(workspaceSlug)}/projects/${projectId}/issues/${issueId}/client/`, { client_id: clientId })
    );
  }

  /** Links a project to a client, or unlinks it with null. */
  async setProjectClient(
    workspaceSlug: string,
    projectId: string,
    clientId: string | null
  ): Promise<{ project_id: string; client_id: string | null }> {
    return this.unwrap(this.put(`${this.base(workspaceSlug)}/projects/${projectId}/client/`, { client_id: clientId }));
  }
}
