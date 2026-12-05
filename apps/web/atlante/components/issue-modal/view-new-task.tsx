/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Dialog, DialogContent } from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import type { TIssue } from "@plane/types";
import { CreateUpdateIssueModal } from "@/components/issues/issue-modal/modal";
import { useAtlanteClient } from "@/atlante/hooks/use-atlante-client";
import { useAtlanteSetIssueClient } from "@/atlante/hooks/use-issue-client";
import { atlantePhasesService } from "@/atlante/hooks/use-phases";
import { atlanteHomeService } from "@/atlante/services/home.service";
import type { TAtlantePhaseColumn } from "@/atlante/types";
import { AtlanteViewTaskProvider } from "./view-context";
import type { TAtlanteViewTask } from "./view-context";

type Props = {
  workspaceSlug: string;
  viewName: string;
  workType: string | null;
  clientId: string | null;
  /** The column whose + was pressed; null for "Nuova task" at the top. */
  column: TAtlantePhaseColumn | null;
  onClose: () => void;
  onCreated?: () => void;
};

/** "Nuova task" from the Sfera or from one of its views: Plane's own window, with only the projects where the person
 * can make tasks and that respect the filters of the view (asked to the server), the project obligatory, and the row
 * that says what the task takes. After Plane has made the task, it gets the kind of work of the view, when the
 * template of its project gives another, and the client of the view, when its project has none. */
export const AtlanteViewNewTask = observer(function AtlanteViewNewTask(props: Props) {
  const { workspaceSlug, viewName, workType, clientId, column, onClose, onCreated } = props;
  const { t } = useTranslation();
  const { getProjectClientId } = useAtlanteClient();
  const setIssueClient = useAtlanteSetIssueClient();
  const { data } = useSWR(
    ["ATLANTE_SFERA_PROJECTS", workspaceSlug, workType, clientId],
    () => atlanteHomeService.getSferaProjects(workspaceSlug, workType, clientId),
    { revalidateOnFocus: false, dedupingInterval: 0 }
  );
  if (!data) return null;
  // With the + of a column: only the projects that have that phase.
  const projects = data.project_ids.filter((id) => !column || !!data.phase_states[id]?.[column.key]);

  if (projects.length === 0)
    return (
      <Dialog
        open
        onOpenChange={(open) => {
          if (!open) onClose();
        }}
      >
        <DialogContent size="sm">
          <div className="flex flex-col gap-4 p-5" data-atlante="view-task-none">
            <h3 className="text-18 font-medium text-secondary">{t("atlante.sfera.views.task.no_project_title")}</h3>
            <p className="text-body-xs-regular text-tertiary">
              {workType
                ? t("atlante.sfera.views.task.no_project_type", { type: t(`atlante.work_types.${workType}`) })
                : t("atlante.sfera.views.task.no_project")}
            </p>
            <div className="flex justify-end">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                onClick={onClose}
                label={t("atlante.duplicate.close")}
              />
            </div>
          </div>
        </DialogContent>
      </Dialog>
    );

  const value: TAtlanteViewTask = {
    viewName,
    workType,
    clientId,
    phase: column,
    stateOf: (projectId) => (column ? data.phase_states[projectId]?.[column.key] : undefined),
    mustChoose: projects.length > 1,
  };

  /** What the view adds once Plane has made the task. Never at the price of the task itself. */
  const afterCreate = async (issue: TIssue) => {
    const projectId = issue.project_id ?? "";
    try {
      if (workType) {
        const choices = await atlantePhasesService.getTaskChoices(workspaceSlug, projectId, issue.id);
        if (choices.work_type !== workType)
          await atlantePhasesService.setTaskChoices(workspaceSlug, projectId, issue.id, { tipo: workType });
      }
      if (clientId && !getProjectClientId(projectId))
        await setIssueClient(workspaceSlug, projectId, issue.id, clientId);
    } finally {
      onCreated?.();
    }
  };

  return (
    <AtlanteViewTaskProvider value={value}>
      <CreateUpdateIssueModal
        isOpen
        onClose={onClose}
        data={{}}
        storeType={EIssuesStoreType.GLOBAL}
        allowedProjectIds={projects}
        onSubmit={afterCreate}
      />
    </AtlanteViewTaskProvider>
  );
});
