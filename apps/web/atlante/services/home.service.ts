/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { API_BASE_URL } from "@plane/constants";
import { APIService } from "@/services/api.service";
import type { TNotices } from "@/atlante/notices";
import type {
  TAtlanteAssignMenu,
  TAtlanteCalendar,
  TAtlanteHome,
  TAtlanteSfera,
  TAtlanteSferaProjects,
  TAtlanteSferaView,
  TAtlanteSferaViewAccess,
  TAtlanteSferaViewSettings,
  TAtlanteYourWork,
  TAtlanteYourWorkBoard,
} from "@/atlante/types";

/** A view as it is sent to be saved: its name, who sees it, the choices of the Sfera and Plane's "Filtri". */
export type TAtlanteSferaViewDraft = {
  name: string;
  access: TAtlanteSferaViewAccess;
  settings: TAtlanteSferaViewSettings;
  filters: Record<string, unknown>;
};

/** The Home by role and Il tuo lavoro (compito 03, pezzo 2) and the calendars (pezzo 3), under /api/atlante/. */
export class AtlanteHomeService extends APIService {
  constructor() {
    super(API_BASE_URL);
  }

  private async unwrap<T>(call: Promise<{ data: T }>): Promise<T> {
    return call
      .then((response) => response?.data)
      .catch((error) => {
        throw error?.response?.data;
      });
  }

  async getHome(workspaceSlug: string): Promise<TAtlanteHome> {
    return this.unwrap(this.get(`/api/atlante/workspaces/${workspaceSlug}/home/`));
  }

  async getAssignMenu(workspaceSlug: string, issueId: string): Promise<TAtlanteAssignMenu> {
    return this.unwrap(this.get(`/api/atlante/workspaces/${workspaceSlug}/home/assegna/${issueId}/`));
  }

  /** `filters`: Plane's "Filtri", as its lists send them. */
  async getYourWork(workspaceSlug: string, userId: string, filters?: string): Promise<TAtlanteYourWork> {
    return this.unwrap(
      this.get(`/api/atlante/workspaces/${workspaceSlug}/il-tuo-lavoro/${userId}/`, { params: { filters } })
    );
  }

  async getYourWorkCalendar(
    workspaceSlug: string,
    userId: string,
    range: [string, string],
    which: string,
    filters?: string
  ): Promise<TAtlanteCalendar> {
    return this.unwrap(
      this.get(`/api/atlante/workspaces/${workspaceSlug}/il-tuo-lavoro/${userId}/calendario/`, {
        params: { da: range[0], a: range[1], date: which, filters },
      })
    );
  }

  async getProjectCalendar(
    workspaceSlug: string,
    projectId: string,
    range: [string, string],
    which: string,
    filters?: string
  ): Promise<TAtlanteCalendar> {
    return this.unwrap(
      this.get(`/api/atlante/workspaces/${workspaceSlug}/projects/${projectId}/calendario/`, {
        params: { da: range[0], a: range[1], date: which, filters },
      })
    );
  }

  /** The Sfera di cristallo (pezzo 4): whether the person sees it, and its tasks. */
  async getSferaAccess(workspaceSlug: string): Promise<{ vede: boolean }> {
    return this.unwrap(this.get(`/api/atlante/workspaces/${workspaceSlug}/sfera/accesso/`));
  }

  /** `filters`: Plane's "Filtri" of the Sfera, as its lists send them. */
  async getSferaCalendar(
    workspaceSlug: string,
    range: [string, string],
    which: string,
    filters?: string
  ): Promise<TAtlanteCalendar> {
    return this.unwrap(
      this.get(`/api/atlante/workspaces/${workspaceSlug}/sfera/calendario/`, {
        params: { da: range[0], a: range[1], date: which, filters },
      })
    );
  }

  async getSfera(workspaceSlug: string, filters?: string): Promise<TAtlanteSfera> {
    return this.unwrap(this.get(`/api/atlante/workspaces/${workspaceSlug}/sfera/`, { params: { filters } }));
  }

  /** The saved views of the Sfera (pezzo 9): only for who sees the Sfera. */
  async getSferaViews(workspaceSlug: string): Promise<TAtlanteSferaView[]> {
    const answer = await this.unwrap<{ views: TAtlanteSferaView[] }>(
      this.get(`/api/atlante/workspaces/${workspaceSlug}/sfera/viste/`)
    );
    return answer.views;
  }

  async createSferaView(workspaceSlug: string, view: TAtlanteSferaViewDraft): Promise<TAtlanteSferaView> {
    return this.unwrap(this.post(`/api/atlante/workspaces/${workspaceSlug}/sfera/viste/`, view));
  }

  async updateSferaView(
    workspaceSlug: string,
    viewId: string,
    changes: Partial<TAtlanteSferaViewDraft>
  ): Promise<TAtlanteSferaView> {
    return this.unwrap(this.patch(`/api/atlante/workspaces/${workspaceSlug}/sfera/viste/${viewId}/`, changes));
  }

  async deleteSferaView(workspaceSlug: string, viewId: string): Promise<void> {
    await this.unwrap(this.delete(`/api/atlante/workspaces/${workspaceSlug}/sfera/viste/${viewId}/`));
  }

  /** The projects a task made from a view can go to, with the state of every phase in each. */
  async getSferaProjects(
    workspaceSlug: string,
    workType: string | null,
    clientId: string | null
  ): Promise<TAtlanteSferaProjects> {
    return this.unwrap(
      this.get(`/api/atlante/workspaces/${workspaceSlug}/sfera/progetti/`, {
        params: { tipo: workType ?? undefined, cliente: clientId ?? undefined },
      })
    );
  }

  /** The page Notifiche (pezzo 5): the notices with their sentences, the unread numbers, the filters. */
  async getNotices(
    workspaceSlug: string,
    params: { scheda: string; stato: string; clienti: string; tipi: string }
  ): Promise<TNotices> {
    return this.unwrap(this.get(`/api/atlante/workspaces/${workspaceSlug}/notifiche/`, { params }));
  }

  async markAllNoticesRead(workspaceSlug: string, scheda: string): Promise<{ lette: number }> {
    return this.unwrap(this.post(`/api/atlante/workspaces/${workspaceSlug}/notifiche/lette/`, { scheda }));
  }

  /** The notices of one row, all read at once (opening the row, or "Segna come letta"). */
  async markNoticesRead(workspaceSlug: string, ids: string[]): Promise<{ lette: number }> {
    return this.unwrap(
      this.post(`/api/atlante/workspaces/${workspaceSlug}/notifiche/lette/`, { scheda: "tutte", ids })
    );
  }

  /** The number on the entry Notifiche: the unread rows, as the tab "Tutte". */
  async getNoticesCount(workspaceSlug: string): Promise<TNotices["counts"]> {
    return this.unwrap(this.get(`/api/atlante/workspaces/${workspaceSlug}/notifiche/conto/`));
  }

  async getYourWorkBoard(workspaceSlug: string, userId: string, filters?: string): Promise<TAtlanteYourWorkBoard> {
    return this.unwrap(
      this.get(`/api/atlante/workspaces/${workspaceSlug}/il-tuo-lavoro/${userId}/bacheca/`, { params: { filters } })
    );
  }
}

export const atlanteHomeService = new AtlanteHomeService();
