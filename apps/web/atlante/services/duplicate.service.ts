/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";
import type {
  TAtlanteCopy,
  TAtlanteCopyTargets,
  TAtlanteProjectCopied,
  TAtlanteProjectCopyChoices,
  TAtlanteProjectCopyForm,
} from "@/atlante/duplicate";

/** The addresses of "Duplica" (compito 03, pezzo 8), under /api/atlante/. The server checks who can. */
export class AtlanteDuplicateService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private task(workspaceSlug: string, projectId: string, issueId: string) {
    return `/api/atlante/workspaces/${workspaceSlug}/projects/${projectId}/issues/${issueId}/duplica/`;
  }

  /** The other projects with the same kind of work where the person can create tasks. */
  async targets(workspaceSlug: string, projectId: string, issueId: string): Promise<TAtlanteCopyTargets> {
    return this.get(this.task(workspaceSlug, projectId, issueId))
      .then((response) => response?.data as TAtlanteCopyTargets)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** "Duplica": the copy, in the same project or in `into`. */
  async duplicateTask(workspaceSlug: string, projectId: string, issueId: string, into?: string): Promise<TAtlanteCopy> {
    return this.post(this.task(workspaceSlug, projectId, issueId), into ? { progetto: into } : {})
      .then((response) => response?.data as TAtlanteCopy)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** "Annulla" of the notice: the ids of the tasks taken away (the copy and the sub-tasks made with it). */
  async undoCopy(workspaceSlug: string, projectId: string, copyId: string): Promise<string[]> {
    return this.post(`${this.task(workspaceSlug, projectId, copyId)}annulla/`, {})
      .then((response) => (response?.data?.removed ?? []) as string[])
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  /** Whether the menu of the task offers "Annulla la copia" to this person (for the sheet, which has no list). */
  async canUndoCopy(workspaceSlug: string, projectId: string, issueId: string): Promise<boolean> {
    return this.get(`${this.task(workspaceSlug, projectId, issueId)}annulla/`)
      .then((response) => response?.data?.can === true)
      .catch(() => false);
  }

  /** What the window "Duplica progetto" proposes. */
  async projectForm(workspaceSlug: string, projectId: string): Promise<TAtlanteProjectCopyForm> {
    return this.get(`/api/atlante/workspaces/${workspaceSlug}/projects/${projectId}/duplica/`)
      .then((response) => response?.data as TAtlanteProjectCopyForm)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async duplicateProject(
    workspaceSlug: string,
    projectId: string,
    choices: TAtlanteProjectCopyChoices
  ): Promise<TAtlanteProjectCopied> {
    return this.post(`/api/atlante/workspaces/${workspaceSlug}/projects/${projectId}/duplica/`, choices)
      .then((response) => response?.data as TAtlanteProjectCopied)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}

export const atlanteDuplicateService = new AtlanteDuplicateService();
