/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";
import type { TAtlanteProjectRow } from "@/atlante/projects-list";

/** Atlante's endpoints about projects, under /api/atlante/. */
export class AtlanteProjectService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  /** The projects the person can see, with the numbers of the list of projects (pezzo 6). */
  async getProjectsList(workspaceSlug: string): Promise<TAtlanteProjectRow[]> {
    return this.get(`/api/atlante/workspaces/${workspaceSlug}/progetti/`)
      .then((response) => (response?.data?.progetti ?? []) as TAtlanteProjectRow[])
      .catch((error) => {
        // With the status, so the page can say why (403: not allowed).
        throw { ...error?.response?.data, status: error?.response?.status as number | undefined };
      });
  }

  /** The code Atlante proposes for a new project with this name (zeta3-progetti#18). */
  async getProjectCode(workspaceSlug: string, name: string): Promise<string> {
    return this.get(`/api/atlante/workspaces/${workspaceSlug}/project-code/`, { params: { name } })
      .then((response) => response?.data?.code as string)
      .catch((error) => {
        throw error?.response?.data;
      });
  }
}
