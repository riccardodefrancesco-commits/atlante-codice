/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useParams } from "next/navigation";
import { useTranslation } from "@plane/i18n";
import type { GroupDropLocation } from "@/components/issues/issue-layouts/utils";
import { getIssueBlockId } from "@/components/issues/issue-layouts/utils";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useIssueStoreType } from "@/hooks/use-issue-layout-store";
import { useIssuesActions } from "@/hooks/use-issues-actions";
import { closeTask, closesTask, greetInColumn } from "@/atlante/closing";

/** For Plane's columns of the board (kanban-group.tsx), when Fatto is open as a column (pezzo 7): the card left
 * there closes the task. It lands where it was left, with the tick inside it and the green halo for 900 ms, and
 * the notice of the closing comes as for the bar. */
export function useAtlanteColumnClosing() {
  const { workspaceSlug } = useParams();
  const { t } = useTranslation();
  const { getStateById } = useProjectState();
  const { getProjectIdentifierById } = useProject();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { updateIssue } = useIssuesActions(useIssueStoreType());

  /** Fatto: leaving a card here closes the task. */
  const isDone = (groupId: string | null | undefined) => getStateById(groupId)?.group === "completed";

  /** True when the drop closes the task: then the closing takes care of it, Plane's drop included. */
  const closeInColumn = (
    source: GroupDropLocation,
    destination: GroupDropLocation,
    handleOnDrop: (source: GroupDropLocation, destination: GroupDropLocation) => Promise<void>
  ) => {
    if (!closesTask(getStateById(source.groupId)?.group, getStateById(destination.groupId)?.group)) return false;
    const issue = getIssueById(source.id ?? "");
    if (!issue) return false;
    const order = issue.sort_order;
    void closeTask({
      workspaceSlug: workspaceSlug?.toString() ?? "",
      projectId: issue.project_id ?? "",
      issueId: issue.id,
      fromStateId: source.groupId ?? "",
      toStateId: destination.groupId ?? "",
      code: `${getProjectIdentifierById(issue.project_id) ?? ""}-${issue.sequence_id}`,
      name: issue.name,
      move: async () => {
        await handleOnDrop(source, destination);
        window.requestAnimationFrame(() =>
          greetInColumn(getIssueBlockId(issue.id, destination.groupId, destination.subGroupId))
        );
      },
      undo: () => updateIssue?.(issue.project_id, issue.id, { state_id: source.groupId, sort_order: order }),
      t,
    });
    return true;
  };

  return { isDone, closeInColumn };
}
