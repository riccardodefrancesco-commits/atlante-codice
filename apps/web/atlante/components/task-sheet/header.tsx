/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { mutate } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { BoardLayoutOutline, ChevronRightOutline, DueDateOutline, StateOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { SelectTooltipSideContext } from "@plane/blocks/select";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TNameDescriptionLoader } from "@plane/types";
import { cn, getDate, renderFormattedPayloadDate, shouldHighlightIssueDueDate } from "@plane/utils";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { StateSelect } from "@/components/dropdowns/state/state-select";
import type { TIssueOperations } from "@/components/issues/issue-detail/root";
import { NameDescriptionUpdateStatus } from "@/components/issues/issue-update-status";
import { IssueTitleInput } from "@/components/issues/title-input";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUserProfile } from "@/hooks/store/user";
import { AtlanteClientBadge } from "@/atlante/components/client-badge";
import { AtlanteClientSelect } from "@/atlante/components/client-select";
import { AtlanteAfterPublication, AtlanteTaskPublication } from "@/atlante/components/phases/publish-date";
import { sheetFocus } from "@/atlante/sheet-focus";
import { AtlanteExecutorInfo, AtlanteTaskToAssign } from "@/atlante/components/phases/role-badges";
import { AtlanteTaskChoices, AtlanteTaskResponsible } from "@/atlante/components/phases/task-choices";
import { AtlanteUrgencySelect } from "@/atlante/components/phases/urgency-select";
import type { TAtlanteRowProps } from "@/atlante/components/task-sheet/row";
import { atlantePhasesService, useAtlanteRefreshTask, useAtlanteTaskChoices } from "@/atlante/hooks/use-phases";
import { useAtlanteIssueClient, useAtlanteSetIssueClient } from "@/atlante/hooks/use-issue-client";
import { useAtlanteClientPermissions } from "@/atlante/hooks/use-client-permissions";
import { sheetKey } from "@/atlante/store/phase-refresh";
import { showClosingNotice } from "@/atlante/closing";
import type { TAtlanteSheet } from "@/atlante/types";
import { adKey } from "@/atlante/text";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  issueOperations: TIssueOperations;
  disabled: boolean;
  sheet: TAtlanteSheet | undefined;
};

/** A box of the header: the name above, the value below, changed with a click as in the old column. */
export function AtlanteSheetFact(props: TAtlanteRowProps & { flush?: boolean; sizing?: boolean }) {
  const { label, appendElement, children, flush = false, sizing = false } = props;
  return (
    // With `sizing` the value gives its column the width (all the boxes of the header, since Rick's test of the
    // pezzo 5); without, it stays inside the column it finds.
    <div
      className={cn("flex min-w-0 flex-col gap-1.5", { "[contain:inline-size]": !sizing })}
      data-atlante="sheet-fact"
    >
      <span className="inline-flex items-center gap-1 text-caption-md-regular text-tertiary">
        {label}
        {appendElement}
      </span>
      {/* Plane's ghost selects have their own padding: the value lines up with the name above. */}
      {/* Every value stays inside its column: what does not fit ends with the dots, whole in the tooltip. */}
      <div className={cn("flex min-h-6 min-w-0 flex-wrap items-center gap-1.5", { "-ml-2": !flush })}>{children}</div>
    </div>
  );
}

/** The phase select is the only one with a frame, as in the design (".sel-f"). */
function PhaseFact(props: TAtlanteRowProps) {
  return <AtlanteSheetFact {...props} flush sizing />;
}

/** Urgency and dates. */
function SizingFact(props: TAtlanteRowProps) {
  return <AtlanteSheetFact {...props} sizing />;
}

/** "Passa a <fase dopo>": only the executor sees it; off with the reason until the round is finished. Into Fatto
 * it closes the task: the notice of the closing, with Annulla and, when everything is in order, Faust (pezzo 7). */
function PassButton(props: Props & { className?: string; wide?: boolean }) {
  const { workspaceSlug, projectId, issueId, sheet, className, wide = false, issueOperations } = props;
  const { t } = useTranslation();
  const refreshTask = useAtlanteRefreshTask();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const [busy, setBusy] = useState(false);
  const pass = sheet?.pass;
  if (!pass || props.disabled) return null;
  // "Passa ad Approvazione cliente": "ad" before a vowel "a", as in the design.

  const go = async () => {
    setBusy(true);
    const before = getIssueById(issueId);
    const back = { state_id: before?.state_id, sort_order: before?.sort_order };
    try {
      const next = await atlantePhasesService.sheetAction(workspaceSlug, projectId, issueId, { azione: "passa" });
      await mutate(sheetKey(issueId), next, { revalidate: false });
      await refreshTask(workspaceSlug, projectId, issueId);
      if (next.closing)
        showClosingNotice({
          closing: next.closing,
          code: next.closing.code,
          name: next.closing.name,
          t,
          // Annulla: back to the phase it came from, then the sheet as it was.
          onUndo: () =>
            void issueOperations
              .update(workspaceSlug, projectId, issueId, back)
              .then(() => mutate(sheetKey(issueId)))
              .then(() => refreshTask(workspaceSlug, projectId, issueId)),
        });
      else
        setToast({
          type: "success",
          title: t(adKey("atlante.sheet.passed", pass.name), { phase: pass.name }),
        });
    } catch (error) {
      const message = (error as { error?: string } | undefined)?.error ?? "";
      setToast({ type: "error", title: t("atlante.sheet.pass_error"), message });
    }
    setBusy(false);
  };

  return (
    <div className={cn("flex shrink-0 flex-col gap-1", wide ? "items-stretch" : "items-end", className)}>
      <Button
        variant="primary"
        size="md"
        stretch={wide ? "full" : "auto"}
        disabled={!pass.enabled}
        loading={busy}
        onClick={() => void go()}
        icon={<ChevronRightOutline width={14} height={14} />}
        iconPosition="end"
        label={t(adKey("atlante.sheet.pass_to", pass.name), { phase: pass.name })}
        data-atlante="sheet-pass"
      />
      {!pass.enabled && pass.reason && (
        <span className="text-caption-md-regular whitespace-nowrap text-tertiary" data-atlante="sheet-pass-reason">
          {pass.reason}
        </span>
      )}
    </div>
  );
}

/** Over the title: the client's code in its color, the project, the code of the task and the kind of work. */
const MetaRow = observer(function MetaRow(props: Props & { isSubmitting: TNameDescriptionLoader }) {
  const { workspaceSlug, projectId, issueId, disabled, isSubmitting } = props;
  const { t } = useTranslation();
  const { getProjectById } = useProject();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { canView } = useAtlanteClientPermissions();
  const { data: client } = useAtlanteIssueClient(workspaceSlug, projectId, issueId);
  const setIssueClient = useAtlanteSetIssueClient();
  const { data: choices } = useAtlanteTaskChoices(workspaceSlug, projectId, issueId);
  const issue = getIssueById(issueId);
  const project = getProjectById(projectId);
  const workType = choices?.work_types.find((item) => item.key === choices.work_type)?.name;
  const dot = <span className="text-placeholder">·</span>;

  const changeClient = async (clientId: string | null) => {
    try {
      await setIssueClient(workspaceSlug, projectId, issueId, clientId);
    } catch (error) {
      const message = (error as { error?: string } | undefined)?.error ?? "";
      setToast({ type: "error", title: t("atlante.client.toast.error"), message });
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2" data-atlante="sheet-meta">
      {canView && client && (
        <>
          {client.editable && !disabled ? (
            <AtlanteClientSelect
              value={client.client_id}
              onChange={(clientId) => void changeClient(clientId)}
              variant="select-ghost-md"
            />
          ) : (
            <AtlanteClientBadge clientId={client.client_id} />
          )}
        </>
      )}
      <span className="text-body-xs-regular text-secondary">{project?.name}</span>
      {dot}
      <span className="font-mono text-caption-md-regular text-tertiary">
        {project?.identifier}-{issue?.sequence_id}
      </span>
      {workType && (
        <>
          {dot}
          <span className="inline-flex items-center gap-1 text-body-xs-regular text-secondary">
            <BoardLayoutOutline width={14} height={14} className="text-tertiary" />
            {workType}
          </span>
        </>
      )}
      {isSubmitting !== "saved" && (
        <span className="ml-auto">
          <NameDescriptionUpdateStatus isSubmitting={isSubmitting} />
        </span>
      )}
    </div>
  );
});

/** Whether the top of the header is stuck to the top of the sheet that scrolls: then a line under it. Sticky one
 * pixel above the edge, the top is no longer whole in sight once it is stuck. */
function useStuck() {
  const ref = useRef<HTMLDivElement>(null);
  const [stuck, setStuck] = useState(false);
  useEffect(() => {
    const element = ref.current;
    if (!element || typeof IntersectionObserver === "undefined") return;
    const watcher = new IntersectionObserver(([entry]) => setStuck(entry.intersectionRatio < 1), { threshold: [1] });
    watcher.observe(element);
    return () => watcher.disconnect();
  }, []);
  return { ref, stuck };
}

/** The header of the sheet (screen 9): always at the top, never folded. The row of the client, the title and the
 * button to pass stay in sight while the sheet scrolls (second test of the pezzo 5): only the content below moves. */
export const AtlanteSheetHeader = observer(function AtlanteSheetHeader(
  props: Props & {
    isSubmitting: TNameDescriptionLoader;
    setIsSubmitting: (value: TNameDescriptionLoader) => void;
    /** The panel of the board, 640 px: the columns closer together. */
    narrow?: boolean;
  }
) {
  const { workspaceSlug, projectId, issueId, issueOperations, disabled, isSubmitting, setIsSubmitting } = props;
  const { t } = useTranslation();
  const deliveryFocus = sheetFocus.of(issueId) === "consegna";
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { getStateById } = useProjectState();
  const { data: userProfile } = useUserProfile();
  const top = useStuck();
  const issue = getIssueById(issueId);
  // "Apri" of the notice of a copy (pezzo 8): the title ready to change, all selected.
  const titleFocus = sheetFocus.of(issueId) === "titolo";
  const titleRef = useRef<HTMLDivElement | null>(null);
  const loaded = !!issue;
  useEffect(() => {
    if (!titleFocus || !loaded) return;
    const timer = window.setTimeout(() => {
      const area = titleRef.current?.querySelector("textarea");
      if (!area) return;
      area.focus();
      area.select();
      sheetFocus.clear();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [titleFocus, loaded]);
  if (!issue) return null;
  const state = getStateById(issue.state_id);
  const update = (data: Parameters<TIssueOperations["update"]>[3]) =>
    issueOperations.update(workspaceSlug, projectId, issueId, data);
  const common = { workspaceSlug, projectId, issueId, disabled };

  // Two pieces next to the sections, not one box: the top sticks for the whole sheet, not only for the header.
  return (
    <>
      <div
        ref={top.ref}
        className={cn(
          "sticky top-[-1px] z-[5] -mx-2 -mt-3 -mb-[15px] flex flex-col gap-3.5 border-b bg-surface-1 px-2 pt-3 pb-2",
          top.stuck ? "border-subtle" : "border-transparent"
        )}
        data-atlante="sheet-top"
        data-stuck={top.stuck || undefined}
      >
        <MetaRow {...props} isSubmitting={isSubmitting} />
        <div className="flex items-start justify-between gap-4">
          <div
            ref={titleRef}
            className="min-w-0 flex-1 [&_textarea]:text-[26px]! [&_textarea]:leading-tight! [&_textarea]:font-semibold! [&>div>div]:text-[26px]"
            data-atlante="sheet-title"
          >
            <IssueTitleInput
              workspaceSlug={workspaceSlug}
              projectId={projectId}
              issueId={issueId}
              isSubmitting={isSubmitting}
              setIsSubmitting={setIsSubmitting}
              issueOperations={issueOperations}
              disabled={disabled}
              value={issue.name}
            />
          </div>
          <PassButton {...props} className="hidden md:flex" />
        </div>
      </div>
      <div className="flex flex-col gap-3.5" data-atlante="sheet-header">
        {/* Opened from "Consegna spostata": this box, where the delivery is, framed as a section (pezzo 5). */}
        {deliveryFocus && (
          <span className="-mb-3 inline-flex w-fit items-center gap-1 rounded-full bg-accent-primary px-2.5 py-0.5 text-caption-sm-medium text-on-color">
            {t("atlante.notices.opened_here")}
          </span>
        )}
        {/* On the phone the box has no frame of its own: with the one of the notice, the same space inside. */}
        <div
          className={cn({ "rounded-[10px] p-3 ring-2 ring-accent-strong md:p-0": deliveryFocus })}
          data-atlante={deliveryFocus ? "sheet-focus" : undefined}
        >
          {/* The tooltips open under the value, never over the name of its column (28 October). */}
          <SelectTooltipSideContext.Provider value="bottom">
            <div
              className={cn(
                "grid grid-cols-2 gap-x-3 gap-y-3.5 md:rounded-[10px] md:border md:border-subtle md:bg-surface-1 md:px-4 md:py-3.5",
                // The columns are as wide as their values (phase, urgency, dates, who is responsible and who executes),
                // spread over the box; when they do not fit, the widest ones give way and their values shorten. Also on
                // the full page: four equal columns cut "Copertina in grafica" next to empty space (Rick's test of the
                // pezzo 5).
                "md:grid-cols-[repeat(4,minmax(0,max-content))] md:justify-between",
                props.narrow ? "md:gap-x-3" : "md:gap-x-6"
              )}
              data-atlante="sheet-facts"
            >
              <PhaseFact icon={StateOutline} label={t("common.state")}>
                <StateSelect
                  testId="work-item-state-select"
                  value={issue.state_id}
                  onChange={(value) => update({ state_id: value })}
                  projectId={projectId}
                  disabled={disabled}
                  variant="select-md"
                  className="max-w-full"
                  tooltip
                />
              </PhaseFact>
              <SizingFact icon={StateOutline} label={t("atlante.urgency.label")}>
                <AtlanteUrgencySelect
                  value={issue.priority}
                  onChange={(value) => update({ priority: value })}
                  disabled={disabled}
                  short
                />
              </SizingFact>
              <SizingFact icon={DueDateOutline} label={t("common.order_by.due_date")}>
                {/* A missing date: the icon and "Aggiungi" in grey, nothing longer (28 October). */}
                <DateSelect
                  testId="work-item-due-date-select"
                  placeholder={t("common.add")}
                  icon={<DueDateOutline />}
                  value={getDate(issue.target_date) ?? null}
                  onChange={(value) => update({ target_date: value ? renderFormattedPayloadDate(value) : null })}
                  disabled={disabled}
                  clearable
                  className={cn({
                    "text-danger-primary": shouldHighlightIssueDueDate(issue.target_date, state?.group),
                  })}
                  weekStartsOn={userProfile?.start_of_the_week}
                  variant="select-ghost-md"
                  showTooltip
                  tooltipHeading={t("common.order_by.due_date")}
                  tooltipEmptyContent={t("atlante.phases.add_date")}
                />
              </SizingFact>
              <AtlanteTaskPublication {...common} Row={SizingFact} withIcon placeholder={t("common.add")} />
              {/* The people widen their column as phase and dates do: their names whole when there is room (Rick's
                test of the pezzo 5); many reviewers are the widest and give way first. */}
              <AtlanteTaskResponsible {...common} Row={SizingFact} />
              <SizingFact icon={StateOutline} label={t("common.assignee")} appendElement={<AtlanteExecutorInfo />}>
                <AtlanteTaskToAssign workspaceSlug={workspaceSlug} projectId={projectId} issueId={issueId} />
                <MemberSelect
                  testId="work-item-assignee-select"
                  value={issue.assignee_ids ?? []}
                  onChange={(value) => update({ assignee_ids: value })}
                  disabled={disabled}
                  projectId={projectId}
                  placeholder={t("issue.add.assignee")}
                  multiple
                  variant="select-ghost-md"
                  showLabel={(issue.assignee_ids?.length ?? 0) <= 1}
                  tooltip={{ heading: t("common.assignee") }}
                />
              </SizingFact>
              <AtlanteTaskChoices {...common} parts={["reviewers"]} Row={SizingFact} showNames />
            </div>
          </SelectTooltipSideContext.Provider>
        </div>
        <AtlanteAfterPublication
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          due={issue.target_date}
        />
        <PassButton {...props} className="md:hidden" wide />
      </div>
    </>
  );
});
