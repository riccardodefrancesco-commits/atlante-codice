/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactElement, ReactNode, SyntheticEvent } from "react";
import { Eye } from "lucide-react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { DueDateOutline, HistoryOutline, MembersOutline, TickOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import type { TIssue, TStateGroups } from "@plane/types";
import { cn, getDate, renderFormattedPayloadDate, shouldHighlightIssueDueDate } from "@plane/utils";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import type { TRenderQuickActions } from "@/components/issues/issue-layouts/list/list-view-types";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUserProfile } from "@/hooks/store/user";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { AtlanteApprovalChip } from "@/atlante/components/phases/approval-chip";
import { AtlanteClientBadge } from "@/atlante/components/client-badge";
import { cardLabel } from "@/atlante/card-label";
import type { TCardLabel } from "@/atlante/card-label";
import { useAtlanteProjectTemplate } from "@/atlante/hooks/use-phases";
import { isTaskToAssign } from "@/atlante/phase-rules";

type Props = {
  issue: TIssue;
  /** Plane's menu of the card (open, copy, archive...), shown on hover, as in Plane's card. None in the
   * preview of a closed phase. */
  menu?: {
    quickActions: TRenderQuickActions;
    cardRef: React.RefObject<HTMLElement | null>;
    customActionButton: ReactElement;
  };
  updateIssue: ((projectId: string | null, issueId: string, data: Partial<TIssue>) => Promise<void>) | undefined;
  isReadOnly: boolean;
  /** The Sfera (pezzo 4): under the title the phase with its icon, since a column holds more phases. */
  showPhase?: boolean;
  /** Il tuo lavoro (pezzo 4): instead of the label and the delivery, "Tocca a te dal..." or "Hai finito...". */
  note?: ReactNode;
  /** Il tuo lavoro: on the way or done, the title in grey. */
  muted?: boolean;
};

const CLOSED = new Set(["completed", "cancelled"]);

const stop = (event: SyntheticEvent) => {
  event.stopPropagation();
  event.preventDefault();
};

/** The new board card (screen 5, version B, approved by Rick on 26 October): a small square in the color of
 * the phase next to the code of the task says whose turn it is; then the client, the title, at most one
 * label, the delivery date and who works on it. */
export const AtlanteKanbanCard = observer(function AtlanteKanbanCard(props: Props) {
  const { issue, menu, updateIssue, isReadOnly, showPhase = false, note, muted = false } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { getProjectIdentifierById } = useProject();
  const { getStateById } = useProjectState();
  const { data: userProfile } = useUserProfile();
  const { isMobile } = usePlatformOS();
  const { data: template } = useAtlanteProjectTemplate(workspaceSlug?.toString() ?? "", issue.project_id ?? "");
  const state = getStateById(issue.state_id);
  const code = `${getProjectIdentifierById(issue.project_id) ?? ""}-${issue.sequence_id}`;
  const label = cardLabel({
    priority: issue.priority,
    closed: CLOSED.has(state?.group ?? ""),
    toAssign: !!template && isTaskToAssign(template.phases, issue.state_id, issue.assignee_ids),
    approvalStatus: issue.atlante_approval_status,
    approvalConsent: issue.atlante_approval_consent,
    approvalDue: issue.atlante_approval_due,
    roundsUsed: issue.atlante_rounds_used,
    roundsIncluded: issue.atlante_rounds_included,
    reviewOpen: issue.atlante_review_open,
    seenIds: issue.atlante_seen_ids,
    reviewerIds: issue.atlante_reviewer_ids,
    chooseRole: issue.atlante_choose_role,
  });
  const update = (data: Partial<TIssue>) => updateIssue?.(issue.project_id, issue.id, data);
  const late = shouldHighlightIssueDueDate(issue.target_date, state?.group);
  const delivery = t("atlante.card.delivery").replaceAll("'", "");

  return (
    <div className="flex flex-col gap-2" data-atlante="card">
      {/* The menu (Plane's three dots) never covers the client's code (rule of 29 October, Duplicare): passing
          over the card the first row narrows by 30 px in 120 ms and the dots sit next to the code, in the corner;
          it stays so while the menu is open; while the card is dragged there are no dots. Whether the menu is open
          comes from its own button (aria-expanded): Plane's switch for it misses a click outside the menu. */}
      <div
        className={cn(
          "relative flex items-center justify-between gap-2 transition-[padding] duration-[120ms] ease-out motion-reduce:transition-none",
          menu && {
            "pr-[30px]": isMobile,
            "group-hover/kanban-block:pr-[30px]": !isMobile,
            "has-[[aria-expanded=true]]:pr-[30px]": true,
            "group-data-[dragging=true]/kanban-block:pr-0": true,
          }
        )}
        data-atlante="card-first-row"
      >
        <span className="flex min-w-0 items-center gap-1.5 text-caption-sm-regular text-tertiary">
          <span
            className="h-2 w-2 shrink-0 rounded-[2px]"
            style={{ backgroundColor: state?.color }}
            title={state?.name}
            data-atlante="card-phase"
          />
          <span className="truncate">{code}</span>
        </span>
        <AtlanteClientBadge clientId={issue.atlante_client_id} projectId={issue.project_id} />
        {menu && (
          // oxlint-disable-next-line jsx_a11y/click-events-have-key-events, jsx_a11y/no-static-element-interactions
          <div
            className={cn(
              // 24 px, 8 px from the corner of the card (its padding is 12 px), with a thin grey border.
              "absolute -top-1 -right-1 flex size-6 items-center justify-center rounded-md border border-subtle-1 bg-layer-2 text-secondary group-data-[dragging=true]/kanban-block:!hidden",
              {
                "hidden group-hover/kanban-block:flex has-[[aria-expanded=true]]:flex": !isMobile,
              }
            )}
            onClick={stop}
            data-atlante="card-menu"
          >
            {menu.quickActions({ issue, parentRef: menu.cardRef, customActionButton: menu.customActionButton })}
          </div>
        )}
      </div>
      <div className="flex flex-col gap-0.5">
        <Tooltip label={issue.name} layout="stacked" disabled={isMobile}>
          <div
            className={cn("line-clamp-1 w-full text-body-sm-medium", muted ? "text-tertiary" : "text-primary")}
            data-atlante="card-title"
          >
            <span>{issue.name}</span>
          </div>
        </Tooltip>
        {showPhase && state && (
          <span
            className="flex min-w-0 items-center gap-1 text-caption-sm-regular text-tertiary"
            data-atlante="card-phase-name"
          >
            <StateGroupIcon stateGroup={state.group as TStateGroups} color={state.color} className="size-3 shrink-0" />
            <span className="truncate">{state.name}</span>
          </span>
        )}
      </div>
      {note ? (
        <div className="flex min-h-5 min-w-0 items-center">{note}</div>
      ) : (
        label && (
          <div className="flex h-5 items-center">
            <CardLabel label={label} issue={issue} />
          </div>
        )
      )}
      <div className={cn("flex items-center justify-between gap-2 text-tertiary", { "flex-row-reverse": !!note })}>
        {/* oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions */}
        <div className={cn("h-5", { hidden: !!note })} onFocus={stop} onClick={stop}>
          <DateSelect
            value={getDate(issue.target_date) ?? null}
            onChange={(date) => void update({ target_date: date ? renderFormattedPayloadDate(date) : null })}
            // Without a delivery the card says so, as in the designs of the pezzi 8 and 9: "Consegna da fissare".
            placeholder={t("atlante.card.delivery_to_set")}
            formatToken={`'${delivery}' d MMM`}
            icon={<DueDateOutline />}
            className={cn({ "text-danger-primary": late })}
            clearable
            disabled={isReadOnly}
            showTooltip
            tooltipHeading={delivery}
            weekStartsOn={userProfile?.start_of_the_week}
            variant="pill-sm"
          />
        </div>
        {/* oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions */}
        <div className="h-5" onFocus={stop} onClick={stop}>
          {issue.assignee_ids?.length ? (
            <MemberSelect
              projectId={issue.project_id ?? undefined}
              value={issue.assignee_ids}
              onChange={(ids) => void update({ assignee_ids: ids })}
              disabled={isReadOnly}
              multiple
              variant="avatar-group-sm"
              placeholder={t("common.assignees")}
              tooltip={{ heading: t("common.assignees") }}
            />
          ) : (
            <span
              className="block h-5 w-5 rounded-full border border-dashed border-strong"
              title={t("atlante.phases.to_assign")}
            />
          )}
        </div>
      </div>
    </div>
  );
});

const CHIP = "inline-flex h-5 shrink-0 items-center gap-1 rounded-sm px-1.5 text-caption-sm-medium";

function CardLabel({ label, issue }: { label: TCardLabel; issue: TIssue }) {
  const { t } = useTranslation();
  switch (label.kind) {
    case "urgente":
      return (
        <span className={cn(CHIP, "bg-danger-subtle text-danger-primary")} data-atlante="card-label">
          <span className="h-1.5 w-1.5 rounded-full bg-danger-primary" />
          {t("atlante.card.urgent")}
        </span>
      );
    case "scegli":
      // Yellow, with the people: in Girato the lead videomaker chooses the editor and the urgency (pezzo 9).
      return (
        <span className={cn(CHIP, "bg-warning-subtle text-warning-primary")} data-atlante="card-label">
          <MembersOutline width={12} height={12} />
          {t(`atlante.card.choose.${label.role}`)}
        </span>
      );
    case "silenzio":
      return (
        <span className={cn(CHIP, "bg-warning-subtle text-warning-primary")} data-atlante="card-label">
          {t("atlante.approval.silent_title")}
        </span>
      );
    case "attesa":
      return <AtlanteApprovalChip issue={issue} />;
    case "pronto":
      return (
        <span className={cn(CHIP, "bg-info-subtle text-info-primary")} data-atlante="card-label">
          {t("atlante.card.ready")}
        </span>
      );
    case "da_assegnare":
      // The empty circle is already where the photo would be.
      return (
        <span className={cn(CHIP, "bg-warning-subtle text-warning-primary")} data-atlante="to-assign">
          {t("atlante.phases.to_assign")}
        </span>
      );
    case "giro_extra":
      return (
        <span className={cn(CHIP, "bg-danger-subtle text-danger-primary")} data-atlante="card-label">
          <HistoryOutline width={12} height={12} />
          {t("atlante.card.round_extra", { number: label.number })}
        </span>
      );
    case "visto":
      return label.seen === label.of ? (
        <span className={cn(CHIP, "bg-success-subtle text-success-primary")} data-atlante="card-label">
          <TickOutline width={12} height={12} />
          {t("atlante.card.seen", { seen: label.seen, of: label.of })}
        </span>
      ) : (
        <span className={cn(CHIP, "border border-subtle text-secondary")} data-atlante="card-label">
          <Eye width={12} height={12} />
          {t("atlante.card.seen", { seen: label.seen, of: label.of })}
        </span>
      );
    case "giro":
      return (
        <span className={cn(CHIP, "border border-subtle text-secondary")} data-atlante="card-label">
          <HistoryOutline width={12} height={12} />
          {t("atlante.card.round", { round: label.round, included: label.included })}
        </span>
      );
  }
}
