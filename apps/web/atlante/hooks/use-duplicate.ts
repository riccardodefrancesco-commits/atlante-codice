/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useMemo } from "react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { CopyOutline, ProjectsOutline, UndoOutline } from "@makeplane/propel/icons";
import type { TContextMenuItem } from "@plane/blocks/context-menu";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import type { TIssue } from "@plane/types";
import { generateWorkItemLink } from "@plane/utils";
import { getIssueBlockId, highlightIssueOnDrop } from "@/components/issues/issue-layouts/utils";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useIssues } from "@/hooks/store/use-issues";
import { useProject } from "@/hooks/store/use-project";
import { useAppRouter } from "@/hooks/use-app-router";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useUser } from "@/hooks/store/user";
import { afterUndo, canUndoCopy, duplicateWindows, showCopyNotice, tellPhaseReceived } from "@/atlante/duplicate";
import type { TAtlanteCopy } from "@/atlante/duplicate";
import { atlanteDuplicateService } from "@/atlante/services/duplicate.service";
import { sheetFocus } from "@/atlante/sheet-focus";

type TErrorBody = { error?: string } | undefined;
/** What every list of tasks of Plane can do with a task already in memory (the drafts have no such list). */
type TList = {
  addIssueToList?: (issueId: string) => void;
  removeIssueFromList?: (issueId: string) => void;
  rootIssueStore?: { issues?: { updateIssue?: (issueId: string, data: Partial<TIssue>) => void } };
};

/** "Duplica" of a task (compito 03, pezzo 8): one click, no window. The server makes the copy; here it enters the
 * list on the screen, on top of its column with the halo, and the notice has Apri and Annulla. `storeType`: the
 * list the menu belongs to (the board of the project when not given). */
export function useAtlanteDuplicate(storeType?: EIssuesStoreType) {
  const { t } = useTranslation();
  const { workspaceSlug, workItem } = useParams();
  const router = useAppRouter();
  const { isMobile } = usePlatformOS();
  const { issues } = useIssues(storeType ?? EIssuesStoreType.PROJECT);
  const list = issues as TList;
  const detail = useIssueDetail();
  const {
    setPeekIssue,
    issue: { fetchIssue },
  } = detail;
  const { getProjectIdentifierById } = useProject();
  const { data: currentUser } = useUser();
  const slug = workspaceSlug?.toString() ?? "";

  /** "Apri": the sheet of the copy, with its title ready to change. */
  const open = useCallback(
    (copy: TAtlanteCopy) => {
      sheetFocus.set(copy.id, "titolo");
      if (isMobile) {
        const [identifier, sequence] = copy.code.split("-");
        router.push(
          generateWorkItemLink({
            workspaceSlug: slug,
            projectId: copy.project_id,
            issueId: copy.id,
            projectIdentifier: identifier ?? getProjectIdentifierById(copy.project_id),
            sequenceId: Number(sequence),
          })
        );
        return;
      }
      setPeekIssue({ workspaceSlug: slug, projectId: copy.project_id, issueId: copy.id });
    },
    [getProjectIdentifierById, isMobile, router, setPeekIssue, slug]
  );

  /** "Annulla" of the notice and "Annulla la copia" of the menu: the copy goes away from the server (board, Home,
   * notices) and from the list on the screen. True when it went away. */
  const undo = useCallback(
    async (copy: Pick<TAtlanteCopy, "id" | "project_id">, code?: string) => {
      try {
        const removed = await atlanteDuplicateService.undoCopy(slug, copy.project_id, copy.id);
        for (const id of removed) list.removeIssueFromList?.(id);
        // The sheet open now, not the one of when the menu was drawn (segnalazione C del 23 novembre).
        const next = afterUndo({
          removed,
          peekId: detail.peekIssue?.issueId,
          pageItem: workItem?.toString(),
          code,
          slug,
          projectId: copy.project_id,
        });
        if (next.closeSheet) setPeekIssue(undefined);
        if (next.goTo) router.push(next.goTo);
        return true;
      } catch (error) {
        setToast({
          type: "error",
          title: t("atlante.duplicate.undo_error"),
          message: (error as TErrorBody)?.error ?? t("atlante.duplicate.retry"),
        });
        // Somebody has worked on it meanwhile: the menu stops offering "Annulla la copia".
        list.rootIssueStore?.issues?.updateIssue?.(copy.id, { atlante_copy_by: null });
        return false;
      }
    },
    [detail, list, router, setPeekIssue, slug, t, workItem]
  );

  /** "Annulla la copia" of the menu of a copy: asked first, because it takes a task away. */
  const undoFromMenu = useCallback(
    (issue: TIssue) => {
      const code = `${getProjectIdentifierById(issue.project_id) ?? ""}-${issue.sequence_id}`;
      duplicateWindows.askUndo(code, issue.name, async () => {
        const gone = await undo({ id: issue.id, project_id: issue.project_id ?? "" }, code);
        if (gone) setToast({ type: "success", title: t("atlante.duplicate.undo_copy_done", { code }) });
      });
    },
    [getProjectIdentifierById, t, undo]
  );

  const duplicate = useCallback(
    async (issue: TIssue, into?: string) => {
      if (!slug || !issue.project_id) return;
      let copy: TAtlanteCopy;
      try {
        copy = await atlanteDuplicateService.duplicateTask(slug, issue.project_id, issue.id, into);
      } catch (error) {
        setToast({
          type: "error",
          title: t("atlante.duplicate.error"),
          message: (error as TErrorBody)?.error ?? t("atlante.duplicate.retry"),
        });
        return;
      }
      // In the same project the copy and its sub-tasks enter the list on the screen; in another one there is
      // nothing to draw here.
      if (copy.project_id === issue.project_id) {
        const made = await Promise.allSettled(
          [copy.id, ...copy.sub_tasks].map((id) => fetchIssue(slug, copy.project_id, id))
        );
        made.forEach((result) => {
          if (result.status === "fulfilled" && result.value?.id) list.addIssueToList?.(result.value.id);
        });
        // The copy is of who has just made it: its menu has "Annulla la copia" at once, as after a reload.
        list.rootIssueStore?.issues?.updateIssue?.(copy.id, { atlante_copy_by: currentUser?.id ?? null });
        // The first phase closed in the bar: its number goes up with the bounce (or it opens, if it was empty).
        tellPhaseReceived(copy.state_id);
        highlightIssueOnDrop(getIssueBlockId(copy.id, copy.state_id, "null"), true);
      }
      showCopyNotice({ copy, onOpen: () => open(copy), onUndo: () => void undo(copy), t });
    },
    [currentUser?.id, fetchIssue, list, open, slug, t, undo]
  );

  return { duplicate, undoFromMenu, myId: currentUser?.id };
}

/** The rows of the menu of a task, in the place of Plane's "Crea una copia": "Duplica" and "Duplica in un altro
 * progetto", which opens the list of the projects with the same kind of work; and, on a copy, "Annulla la copia" for
 * who made it while nobody has worked on it. The same rows in the three dots of the card, with the right button, and
 * in the menu of the sheet. */
export function useAtlanteDuplicateItems(props: {
  issue: TIssue;
  shouldRender: boolean;
  storeType?: EIssuesStoreType;
}): { same: TContextMenuItem; elsewhere: TContextMenuItem; undoCopy: TContextMenuItem } {
  const { issue, shouldRender, storeType } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { duplicate, undoFromMenu, myId } = useAtlanteDuplicate(storeType);
  // The lists say who made the copy; a task read by itself (the sheet opened from its address) does not, so the
  // server is asked, once and only then.
  const unknown = shouldRender && issue.atlante_copy_by === undefined && !!workspaceSlug && !!issue.project_id;
  const { data: asked } = useSWR(
    unknown ? `ATLANTE_COPY_UNDO_${issue.id}` : null,
    () => atlanteDuplicateService.canUndoCopy(workspaceSlug?.toString() ?? "", issue.project_id ?? "", issue.id),
    { revalidateOnFocus: false }
  );
  const mine = issue.atlante_copy_by === undefined ? asked === true : canUndoCopy(issue.atlante_copy_by, myId);
  return useMemo(
    () => ({
      same: {
        key: "atlante-duplicate",
        title: t("atlante.duplicate.task"),
        icon: CopyOutline,
        action: () => void duplicate(issue),
        shouldRender,
      },
      elsewhere: {
        key: "atlante-duplicate-elsewhere",
        title: t("atlante.duplicate.elsewhere"),
        // The icon of Progetti, as in the design: the two rows are told apart at a glance.
        icon: ProjectsOutline,
        action: () => duplicateWindows.pickProject(issue, (projectId) => void duplicate(issue, projectId)),
        shouldRender,
      },
      undoCopy: {
        key: "atlante-undo-copy",
        title: t("atlante.duplicate.undo_copy"),
        icon: UndoOutline,
        action: () => undoFromMenu(issue),
        shouldRender: shouldRender && mine,
      },
    }),
    [duplicate, issue, mine, shouldRender, t, undoFromMenu]
  );
}
