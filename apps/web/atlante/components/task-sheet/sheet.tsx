/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import type { TNameDescriptionLoader } from "@plane/types";
import { EIssueServiceType } from "@plane/types";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { CommentCreate } from "@/components/comments/comment-create";
import { useWorkItemCommentOperations } from "@/components/issues/issue-detail/issue-activity/helper";
import type { TIssueOperations } from "@/components/issues/issue-detail/root";
import { IssueDetailWidgetModals } from "@/components/issues/issue-detail-widgets/issue-detail-widget-modals";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useUser } from "@/hooks/store/user";
import useReloadConfirmations from "@/hooks/use-reload-confirmation";
import useSize from "@/hooks/use-window-size";
import { AtlanteApprovalBox } from "@/atlante/components/phases/approval-box";
import { AtlanteReviewsSection } from "@/atlante/components/phases/reviews-section";
import { AtlanteSheetHeader } from "@/atlante/components/task-sheet/header";
import {
  AtlanteSheetComments,
  AtlanteSheetDescription,
  AtlanteSheetDetails,
  AtlanteSheetFiles,
  AtlanteSheetHistory,
  AtlanteSheetSubTasks,
} from "@/atlante/components/task-sheet/sections";
import { atlantePhasesService, useAtlanteCanSeePhases, useAtlanteSheet } from "@/atlante/hooks/use-phases";
import { blockInProgress } from "@/atlante/reviews";
import { sheetFocus } from "@/atlante/sheet-focus";
import { reviewsKey } from "@/atlante/store/phase-refresh";
import type { TSheetMode } from "@/atlante/task-sheet";
import { hasText, sectionMode } from "@/atlante/task-sheet";
import type { TAtlanteSheetAction, TAtlanteSheetSectionKey } from "@/atlante/types";

/** How much of the section a notice opened must be in sight for the sheet to stay still, header on top. */
const SEEN_ENOUGH = 120;
/** The space between the top of the header, stuck, and the section a notice opened. */
const SECTION_GAP = 6;

function scrollParentOf(element: HTMLElement): HTMLElement | null {
  for (let parent = element.parentElement; parent; parent = parent.parentElement) {
    const { overflowY } = getComputedStyle(parent);
    if ((overflowY === "auto" || overflowY === "scroll") && parent.scrollHeight > parent.clientHeight) return parent;
  }
  return null;
}

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  issueOperations: TIssueOperations;
  isEditable: boolean;
  isArchived: boolean;
  /** "page": a column of 800 px in the middle; "panel": the side panel of the board, 640 px. */
  variant: "page" | "panel";
};

/** The clean sheet of a task (screen 9, approved by Rick on 27 October): the header always at the top, the
 * box of the client's approval, then the sections closed with a number, the field of the comments at the
 * bottom. The same sheet on the full page, in the panel of the board and on the phone. */
export const AtlanteTaskSheet = observer(function AtlanteTaskSheet(props: Props) {
  const { workspaceSlug, projectId, issueId, issueOperations, isEditable, isArchived, variant } = props;
  const disabled = !isEditable || isArchived;
  const [isSubmitting, setIsSubmitting] = useState<TNameDescriptionLoader>("saved");
  const { setShowAlert } = useReloadConfirmations(isSubmitting === "submitting");
  const { data: currentUser } = useUser();
  const windowSize = useSize();
  const {
    issue: { getIssueById },
    peekIssue,
    subIssues: { fetchSubIssues, subIssuesByIssueId },
  } = useIssueDetail();
  const canSee = useAtlanteCanSeePhases(workspaceSlug, projectId);
  const { data: sheet, mutate } = useAtlanteSheet(workspaceSlug, projectId, issueId);
  // The same answer the Revisioni section reads: is a round in progress?
  const { data: reviewsData } = useSWR(canSee && issueId ? reviewsKey(issueId) : null, () =>
    atlantePhasesService.getReviews(workspaceSlug, projectId, issueId)
  );
  const activityOperations = useWorkItemCommentOperations(workspaceSlug, projectId, issueId);
  // What the person opened or closed in this visit, shown at once while the server remembers it.
  const [chosen, setChosen] = useState<Partial<Record<TAtlanteSheetSectionKey, TSheetMode>>>({});
  // Opened from a notice: its section open, with "Aperta qui dalla notifica" (pezzo 5).
  const { t } = useTranslation();
  const focus = sheetFocus.of(issueId);
  const focusComment = sheetFocus.commentId;
  // The header stays in sight (Rick's tests of the pezzo 5): the sheet scrolls only when the section, or the comment,
  // would start below the bottom of the panel; "Consegna spostata" is in the header itself, nothing to scroll. Only the
  // sheet moves, never the page around it, and the section stops under the top of the header, which stays.
  useEffect(() => {
    if (!focus) return;
    const timer = setTimeout(() => {
      const section = document.querySelector<HTMLElement>('[data-atlante="sheet-focus"]');
      const comment = focusComment ? document.getElementById(`comment-${focusComment}`) : null;
      const target = section ?? comment;
      const parent = target && scrollParentOf(target);
      if (!target || !parent) return;
      // Where an element is from the top of the sheet, and the room left between the header on top and the comment bar.
      const offsetOf = (element: HTMLElement) =>
        element.getBoundingClientRect().top - parent.getBoundingClientRect().top + parent.scrollTop;
      const top = document.querySelector<HTMLElement>('[data-atlante="sheet-top"]')?.offsetHeight ?? 0;
      const bar = document.querySelector<HTMLElement>('[data-atlante="sheet-comment-bar"]')?.offsetHeight ?? 0;
      // In sight with the sheet scrolled to `from`: enough of it above the comment bar.
      const inSight = (element: HTMLElement | null, from: number) =>
        !element || offsetOf(element) - from + SEEN_ENOUGH <= parent.clientHeight - bar;
      let to = 0;
      if (focus !== "consegna" && !(inSight(target, 0) && inSight(comment, 0))) {
        // The section with its label "Aperta qui dalla notifica"; the comment the notice is about, when it would stay
        // below the comment bar.
        to = offsetOf(target) - top - SECTION_GAP;
        if (comment && !inSight(comment, to)) to = offsetOf(comment) - top - SECTION_GAP;
      }
      parent.scrollTo({ top: Math.max(0, to), behavior: "smooth" });
    }, 500);
    return () => clearTimeout(timer);
  }, [focus, focusComment, issueId]);
  const issue = getIssueById(issueId);
  const subCount = issue?.sub_issues_count ?? 0;

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    if (isSubmitting === "submitted") {
      setShowAlert(false);
      timer = setTimeout(() => setIsSubmitting("saved"), 2000);
    } else if (isSubmitting === "submitting") setShowAlert(true);
    return () => clearTimeout(timer);
  }, [isSubmitting, setShowAlert]);

  // The sub-tasks are needed closed too: the summary counts the done ones, and one of mine opens the section.
  useEffect(() => {
    if (subCount > 0) void fetchSubIssues(workspaceSlug, projectId, issueId);
  }, [workspaceSlug, projectId, issueId, subCount, fetchSubIssues]);

  if (!issue) return null;
  // In the panel and on the phone the summaries are shorter (screen 9).
  const compact = variant === "panel" || windowSize[0] < 768;
  const mySubTask = (subIssuesByIssueId(issueId) ?? []).some((id) =>
    getIssueById(id)?.assignee_ids?.includes(currentUser?.id ?? "")
  );
  const reviews = reviewsData?.reviews;
  const facts = {
    hasDescription: hasText(issue.description_html),
    roundInProgress: !!(reviews && blockInProgress(reviews)),
    mention: sheet?.mention ?? null,
    roundSince: sheet?.round_since ?? null,
    mySubTask,
  };
  const modeOf = (key: TAtlanteSheetSectionKey) =>
    chosen[key] ?? (focus === key ? "aperta" : sectionMode(key, sheet?.sections ?? {}, facts));
  /** The section a notice opened: a frame of the main color and the label over it (design of 28 October). */
  const framed = (key: TAtlanteSheetSectionKey, content: ReactNode) =>
    focus === key ? (
      <div className="flex flex-col gap-1.5" data-atlante="sheet-focus">
        <span className="inline-flex w-fit items-center gap-1 rounded-full bg-accent-primary px-2.5 py-0.5 text-caption-sm-medium text-on-color">
          {t("atlante.notices.opened_here")}
        </span>
        <div className="rounded-[10px] ring-2 ring-accent-strong">{content}</div>
      </div>
    ) : (
      content
    );

  // A choice that is not saved stays for this visit: the sheet works the same, only less remembered.
  const send = async (action: TAtlanteSheetAction) => {
    try {
      await mutate(await atlantePhasesService.sheetAction(workspaceSlug, projectId, issueId, action), {
        revalidate: false,
      });
    } catch {
      // nothing to tell: the section is already open or closed on screen
    }
  };
  const remember = (key: TAtlanteSheetSectionKey) => (mode: TSheetMode) => {
    if (focus === key) sheetFocus.clear(); // chosen by hand: the frame of the notice goes
    setChosen((before) => ({ ...before, [key]: mode }));
    void send({ azione: "sezione", sezione: key, modo: mode === "chiusa" ? "chiusa" : "aperta" });
  };
  const markRead = () => {
    if (sheet?.mention) void send({ azione: "letto" });
  };
  const focusCommentBar = () => {
    markRead();
    const editor = document.querySelector<HTMLElement>('[data-atlante="sheet-comment-bar"] .ProseMirror');
    editor?.focus();
  };
  const section = (key: TAtlanteSheetSectionKey) => ({
    workspaceSlug,
    projectId,
    issueId,
    disabled,
    compact,
    mode: modeOf(key),
    setMode: remember(key),
  });

  return (
    <div
      className={cn("flex min-h-full flex-col", {
        // A column of 800 px, with its margin also when the window leaves less room (second test of the pezzo 5:
        // at 1053 px the title and the boxes touched the menu on the left and the edge on the right).
        "mx-auto w-full max-w-[864px] px-4 pt-7 md:px-8": variant === "page",
        "w-full px-6 pt-5": variant === "panel",
      })}
      data-atlante="task-sheet"
      data-variant={variant}
    >
      <div className="flex flex-col gap-5 pb-6">
        <AtlanteSheetHeader
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          issueOperations={issueOperations}
          disabled={disabled}
          sheet={sheet}
          narrow={variant === "panel"}
          isSubmitting={isSubmitting}
          setIsSubmitting={setIsSubmitting}
        />

        {/* The box of the client's approval or of the materials (table 15), between the header and the sections. */}
        <AtlanteApprovalBox workspaceSlug={workspaceSlug} projectId={projectId} issueId={issueId} disabled={disabled} />

        <div className="flex flex-col gap-2" data-atlante="sheet-sections">
          <AtlanteSheetDescription
            {...section("descrizione")}
            issueOperations={issueOperations}
            setIsSubmitting={setIsSubmitting}
          />
          {framed(
            "revisioni",
            <AtlanteReviewsSection
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              disabled={disabled}
              compact={compact}
              mode={modeOf("revisioni")}
              onModeChange={remember("revisioni")}
            />
          )}
          {framed(
            "commenti",
            <AtlanteSheetComments
              {...section("commenti")}
              activityOperations={activityOperations}
              sheet={sheet}
              onRead={markRead}
              onReply={focusCommentBar}
            />
          )}
          <AtlanteSheetFiles {...section("file")} />
          <AtlanteSheetSubTasks {...section("sotto_task")} />
          {framed("dettagli", <AtlanteSheetDetails {...section("dettagli")} issueOperations={issueOperations} />)}
          <AtlanteSheetHistory {...section("storico")} activityOperations={activityOperations} />
        </div>
      </div>

      {/* The field of the comments, always at the bottom, also with Commenti closed. */}
      {!isArchived && (
        <div
          className="sticky bottom-0 z-[4] mt-auto bg-surface-1 pt-2 pb-4"
          data-atlante="sheet-comment-bar"
          onFocusCapture={markRead}
        >
          <CommentCreate
            workspaceSlug={workspaceSlug}
            entityId={issueId}
            activityOperations={activityOperations}
            projectId={projectId}
          />
        </div>
      )}

      {(variant === "panel" || !peekIssue) && (
        <IssueDetailWidgetModals
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          issueServiceType={EIssueServiceType.ISSUES}
        />
      )}
    </div>
  );
});
