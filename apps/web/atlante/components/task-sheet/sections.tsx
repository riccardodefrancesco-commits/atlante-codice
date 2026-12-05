/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef } from "react";
import { observer } from "mobx-react";
import {
  AddOutline,
  AttachOutline,
  ChatOutline,
  CyclesOutline,
  EstimateOutline,
  LabelsOutline,
  ModuleOutline,
  PagesOutline,
  ParentOutline,
  PropertiesOutline,
  RelationsOutline,
  SubWorkItemsOutline,
  TimelineLayoutOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { E_SORT_ORDER, EActivityFilterType } from "@plane/constants";
import type { EditorRefApi } from "@plane/editor";
import { useTranslation } from "@plane/i18n";
import type { TIssueActivity, TNameDescriptionLoader } from "@plane/types";
import { EFileAssetType, EIssueServiceType } from "@plane/types";
import { cn } from "@plane/utils";
import { CommentCard } from "@/components/comments/card/root";
import { DescriptionVersionsRoot } from "@/components/core/description-versions";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { EstimateSelect } from "@/components/dropdowns/estimate/estimate-select";
import { DescriptionInput } from "@/components/editor/rich-text/description-input";
import { IssueCycleSelect } from "@/components/issues/issue-detail/cycle-select";
import { IssueActivityCommentRoot } from "@/components/issues/issue-detail/issue-activity/activity-comment-root";
import { IssueLabel } from "@/components/issues/issue-detail/label";
import { IssueModuleSelect } from "@/components/issues/issue-detail/module-select";
import type { TIssueOperations } from "@/components/issues/issue-detail/root";
import { IssueAttachmentsCollapsibleContent } from "@/components/issues/issue-detail-widgets/attachments/content";
import { IssueAttachmentActionButton } from "@/components/issues/issue-detail-widgets/attachments/quick-action-button";
import { IssueLinksCollapsibleContent } from "@/components/issues/issue-detail-widgets/links/content";
import { IssueLinksActionButton } from "@/components/issues/issue-detail-widgets/links/quick-action-button";
import { RelationsCollapsibleContent } from "@/components/issues/issue-detail-widgets/relations/content";
import { RelationActionButton } from "@/components/issues/issue-detail-widgets/relations/quick-action-button";
import { SubIssuesCollapsibleContent } from "@/components/issues/issue-detail-widgets/sub-issues/content";
import { SubIssuesActionButton } from "@/components/issues/issue-detail-widgets/sub-issues/quick-action-button";
import { IssueParentSelectRoot } from "@/components/issues/parent-select-root";
import { useProjectEstimates } from "@/hooks/store/estimates";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import type { TCommentsOperations } from "@plane/types";
import { WorkItemVersionService } from "@/services/issue";
import { AtlanteTaskChoices } from "@/atlante/components/phases/task-choices";
import { useAtlanteTaskChoices } from "@/atlante/hooks/use-phases";
import type { TAtlanteRowProps } from "@/atlante/components/task-sheet/row";
import { AtlanteSheetSection } from "@/atlante/components/task-sheet/section";
import type { TSheetMode } from "@/atlante/task-sheet";
import { closingTwins, descriptionLines, historyLine, plainText, relativeDay } from "@/atlante/task-sheet";
import type { TAtlanteSheet } from "@/atlante/types";
import { personName } from "@/atlante/person-name";
import { dated } from "@/atlante/text";

const workItemVersionService = new WorkItemVersionService();

export type TSectionProps = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  disabled: boolean;
  /** In the panel and on the phone the summaries are shorter. */
  compact: boolean;
  mode: TSheetMode;
  setMode: (mode: TSheetMode) => void;
};

type TT = ReturnType<typeof useTranslation>["t"];

/** "oggi alle 10:20", "ieri alle 17:40", "14 ott". */
export function whenText(t: TT, iso: string, withTime = true) {
  const day = relativeDay(iso, new Date());
  if (day.kind === "oggi") return withTime ? t("atlante.sheet.today_at", { time: day.time }) : t("atlante.sheet.today");
  if (day.kind === "ieri")
    return withTime ? t("atlante.sheet.yesterday_at", { time: day.time }) : t("atlante.sheet.yesterday");
  return day.date;
}

const LINK = "text-caption-md-medium text-link-primary hover:underline";

/** Descrizione: half open with the first three lines when there is text, the editor when open. */
export const AtlanteSheetDescription = observer(function AtlanteSheetDescription(
  props: TSectionProps & {
    issueOperations: TIssueOperations;
    setIsSubmitting: (value: TNameDescriptionLoader) => void;
  }
) {
  const { workspaceSlug, projectId, issueId, disabled, compact, mode, setMode, issueOperations, setIsSubmitting } =
    props;
  const { t } = useTranslation();
  const editorRef = useRef<EditorRefApi>(null);
  const {
    issue: { getIssueById },
    activity: { getActivitiesByIssueId, getActivityById },
  } = useIssueDetail();
  const { getUserDetails } = useMember();
  const issue = getIssueById(issueId);
  if (!issue) return null;
  const lines = descriptionLines(issue.description_html);
  const text = plainText(issue.description_html);
  // The last change of the description in the history, otherwise who created the task.
  let changed: TIssueActivity | undefined;
  for (const id of getActivitiesByIssueId(issueId) ?? []) {
    const activity = getActivityById(id);
    if (activity?.field === "description") changed = activity;
  }
  const author = personName(getUserDetails(changed?.actor ?? issue.created_by ?? "")) || undefined;
  const at = changed?.created_at ?? issue.created_at;
  let summary: string | undefined;
  if (!text && !lines) summary = t("atlante.sheet.description_empty");
  else if (mode === "chiusa") summary = compact ? undefined : text.slice(0, 90) + (text.length > 90 ? "…" : "");
  else if (!compact && author && at)
    summary = t("atlante.sheet.description_changed", { name: author, when: whenText(t, at, false) });

  return (
    <AtlanteSheetSection
      sectionKey="descrizione"
      icon={PagesOutline}
      title={t("atlante.sheet.description")}
      summary={summary}
      mode={mode}
      onToggle={() => setMode(mode === "chiusa" ? "aperta" : "chiusa")}
    >
      {mode === "mezza" ? (
        <>
          <button
            type="button"
            className="line-clamp-3 text-left text-body-sm-regular whitespace-pre-line text-secondary"
            onClick={() => setMode("aperta")}
          >
            {text}
          </button>
          <button type="button" className={cn(LINK, "self-start")} onClick={() => setMode("aperta")}>
            {compact || lines <= 3 ? t("atlante.sheet.show_all") : t("atlante.sheet.show_all_lines", { count: lines })}
          </button>
        </>
      ) : (
        <>
          <DescriptionInput
            issueSequenceId={issue.sequence_id}
            containerClassName="-ml-6 border-none p-0! pl-6!"
            disabled={disabled}
            editorRef={editorRef}
            entityId={issue.id}
            fileAssetType={EFileAssetType.ISSUE_DESCRIPTION}
            initialValue={issue.description_html}
            key={issue.id}
            onSubmit={async (value, isMigrationUpdate) => {
              await issueOperations.update(workspaceSlug, projectId, issue.id, {
                description_html: value.description_html,
                ...(isMigrationUpdate ? { skip_activity: "true" } : {}),
              });
            }}
            projectId={projectId}
            setIsSubmitting={setIsSubmitting}
            workspaceSlug={workspaceSlug}
          />
          {!disabled && (
            <div className="flex justify-end">
              <DescriptionVersionsRoot
                className="flex-shrink-0"
                entityInformation={{
                  createdAt: issue.created_at ? new Date(issue.created_at) : new Date(),
                  createdByDisplayName: personName(getUserDetails(issue.created_by ?? "")),
                  id: issueId,
                  isRestoreDisabled: disabled,
                }}
                fetchHandlers={{
                  listDescriptionVersions: (id) =>
                    workItemVersionService.listDescriptionVersions(workspaceSlug, projectId, id),
                  retrieveDescriptionVersion: (id, versionId) =>
                    workItemVersionService.retrieveDescriptionVersion(workspaceSlug, projectId, id, versionId),
                }}
                handleRestore={(html) => editorRef.current?.setEditorValue(html, true)}
                projectId={projectId}
                workspaceSlug={workspaceSlug}
              />
            </div>
          )}
        </>
      )}
    </AtlanteSheetSection>
  );
});

/** Commenti: only the people. Half open with the @ mention not read yet; open with every comment. */
export const AtlanteSheetComments = observer(function AtlanteSheetComments(
  props: TSectionProps & {
    activityOperations: TCommentsOperations;
    sheet: TAtlanteSheet | undefined;
    onRead: () => void;
    onReply: () => void;
  }
) {
  const { workspaceSlug, projectId, issueId, disabled, compact, mode, setMode, activityOperations, sheet } = props;
  const { t } = useTranslation();
  const {
    comment: { getCommentsByIssueId, getCommentById },
  } = useIssueDetail();
  const { getUserDetails } = useMember();
  const { getProjectById } = useProject();
  const ids = getCommentsByIssueId(issueId) ?? [];
  const comments = ids.map((id) => getCommentById(id)).filter((comment) => comment !== undefined);
  const last = comments.reduce<(typeof comments)[number] | undefined>(
    (latest, comment) => (!latest || comment.created_at > latest.created_at ? comment : latest),
    undefined
  );
  const lastName = last ? personName(getUserDetails(last.actor)) || undefined : undefined;
  const mention = sheet?.mention ? getCommentById(sheet.mention.comment_id) : undefined;
  const summary =
    compact || !last || !lastName
      ? undefined
      : t("atlante.sheet.comments_last", { name: lastName, when: whenText(t, last.created_at) });

  return (
    <AtlanteSheetSection
      sectionKey="commenti"
      icon={ChatOutline}
      title={t("atlante.sheet.comments")}
      count={comments.length}
      summary={summary ?? (comments.length === 0 && !compact ? t("atlante.sheet.comments_none") : undefined)}
      mode={mode}
      onToggle={() => {
        if (mode === "chiusa") props.onRead();
        setMode(mode === "chiusa" ? "aperta" : "chiusa");
      }}
    >
      {mode === "mezza" && mention ? (
        <>
          <span className="self-start rounded-sm bg-accent-subtle px-1.5 py-0.5 text-caption-sm-medium text-accent-primary">
            {t("atlante.sheet.called_you")}
          </span>
          <CommentCard
            workspaceSlug={workspaceSlug}
            entityId={issueId}
            comment={mention}
            activityOperations={activityOperations}
            ends={undefined}
            showAccessSpecifier={!!getProjectById(projectId)?.anchor}
            showCopyLinkOption
            disabled={disabled}
            projectId={projectId}
            enableReplies
          />
          <span className="flex items-center gap-1 text-caption-md-medium">
            <button
              type="button"
              className={LINK}
              onClick={() => {
                props.onRead();
                setMode("aperta");
              }}
            >
              {t("atlante.sheet.show_all_comments", { count: comments.length })}
            </button>
            <span className="text-tertiary">·</span>
            <button type="button" className={LINK} onClick={props.onReply}>
              {t("atlante.sheet.reply")}
            </button>
          </span>
        </>
      ) : comments.length === 0 ? (
        <span className="text-body-xs-regular text-tertiary">{t("atlante.sheet.comments_empty")}</span>
      ) : (
        <IssueActivityCommentRoot
          projectId={projectId}
          workspaceSlug={workspaceSlug}
          isIntakeIssue={false}
          issueId={issueId}
          selectedFilters={[EActivityFilterType.COMMENT]}
          activityOperations={activityOperations}
          showAccessSpecifier={!!getProjectById(projectId)?.anchor}
          disabled={disabled}
          sortOrder={E_SORT_ORDER.ASC}
        />
      )}
    </AtlanteSheetSection>
  );
});

/** File e link: the attachments and the links, "Aggiungi" inside. */
export const AtlanteSheetFiles = observer(function AtlanteSheetFiles(props: TSectionProps) {
  const { workspaceSlug, projectId, issueId, disabled, compact, mode, setMode } = props;
  const { t } = useTranslation();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const issue = getIssueById(issueId);
  const files = issue?.attachment_count ?? 0;
  const links = issue?.link_count ?? 0;
  // "2 file, 1 link": only what there is.
  const parts = [
    files ? (files === 1 ? t("atlante.sheet.file_one") : t("atlante.sheet.files", { count: files })) : null,
    links ? (links === 1 ? t("atlante.sheet.link_one") : t("atlante.sheet.links", { count: links })) : null,
  ].filter(Boolean);
  const summary = parts.length ? parts.join(", ") : compact ? undefined : t("atlante.sheet.files_none");
  const add = "flex items-center gap-1.5 text-body-xs-regular text-tertiary hover:text-secondary";

  return (
    <AtlanteSheetSection
      sectionKey="file"
      icon={AttachOutline}
      title={t("atlante.sheet.files_title")}
      count={files + links}
      summary={summary}
      mode={mode}
      onToggle={() => setMode(mode === "chiusa" ? "aperta" : "chiusa")}
    >
      <IssueAttachmentsCollapsibleContent
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        issueId={issueId}
        disabled={disabled}
        issueServiceType={EIssueServiceType.ISSUES}
      />
      <IssueLinksCollapsibleContent
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        issueId={issueId}
        disabled={disabled}
        issueServiceType={EIssueServiceType.ISSUES}
      />
      {!disabled && (
        <div className="flex flex-wrap items-center gap-4">
          <IssueAttachmentActionButton
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            issueId={issueId}
            issueServiceType={EIssueServiceType.ISSUES}
            customButton={
              <span className={add} data-atlante="sheet-add-file">
                <AddOutline width={16} height={16} />
                {t("atlante.sheet.add_file")}
              </span>
            }
          />
          <IssueLinksActionButton
            issueServiceType={EIssueServiceType.ISSUES}
            customButton={
              <span className={add} data-atlante="sheet-add-link">
                <AddOutline width={16} height={16} />
                {t("atlante.sheet.add_link")}
              </span>
            }
          />
        </div>
      )}
    </AtlanteSheetSection>
  );
});

/** Sotto-task: how many are done, with a bar; "Aggiungi" inside. */
export const AtlanteSheetSubTasks = observer(function AtlanteSheetSubTasks(props: TSectionProps) {
  const { workspaceSlug, projectId, issueId, disabled, mode, setMode } = props;
  const { t } = useTranslation();
  const {
    issue: { getIssueById },
    subIssues: { stateDistributionByIssueId, subIssuesByIssueId },
  } = useIssueDetail();
  const issue = getIssueById(issueId);
  const total = subIssuesByIssueId(issueId)?.length ?? issue?.sub_issues_count ?? 0;
  const done = stateDistributionByIssueId(issueId)?.completed?.length ?? 0;

  return (
    <AtlanteSheetSection
      sectionKey="sotto_task"
      icon={SubWorkItemsOutline}
      title={t("atlante.sheet.sub_tasks")}
      count={total}
      summary={total ? t("atlante.sheet.sub_tasks_done", { done, total }) : undefined}
      extra={
        total ? (
          <span className="inline-flex h-1.5 w-14 shrink-0 overflow-hidden rounded-full bg-layer-3">
            <span className="bg-success-primary" style={{ width: `${Math.round((done / total) * 100)}%` }} />
          </span>
        ) : undefined
      }
      mode={mode}
      onToggle={() => setMode(mode === "chiusa" ? "aperta" : "chiusa")}
    >
      {total > 0 && (
        <SubIssuesCollapsibleContent
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          parentIssueId={issueId}
          disabled={disabled}
          issueServiceType={EIssueServiceType.ISSUES}
        />
      )}
      {!disabled && (
        <SubIssuesActionButton
          issueId={issueId}
          disabled={disabled}
          issueServiceType={EIssueServiceType.ISSUES}
          customButton={
            <span
              className="flex items-center gap-1.5 text-body-xs-regular text-tertiary hover:text-secondary"
              data-atlante="sheet-add-sub-task"
            >
              <AddOutline width={16} height={16} />
              {t("atlante.sheet.add_sub_task")}
            </span>
          }
        />
      )}
    </AtlanteSheetSection>
  );
});

/** A row of Dettagli: the name on the left, 150 px, the value on the right. */
export function AtlanteSheetDetailRow(props: TAtlanteRowProps) {
  const { icon: Icon, label, appendElement, children } = props;
  return (
    <div className="flex items-start gap-2.5 py-0.5" data-atlante="sheet-detail">
      <span className="flex h-7.5 w-[150px] shrink-0 items-center gap-1.5 text-body-xs-regular text-tertiary">
        <Icon className="size-4 shrink-0" />
        <span className="truncate">{label}</span>
        {appendElement}
      </span>
      <div className="flex min-w-0 grow flex-wrap items-center gap-1">{children}</div>
    </div>
  );
}

/** Dettagli: what the old right column had and the header has not. */
export const AtlanteSheetDetails = observer(function AtlanteSheetDetails(
  props: TSectionProps & { issueOperations: TIssueOperations }
) {
  const { workspaceSlug, projectId, issueId, disabled, compact, mode, setMode, issueOperations } = props;
  const { t } = useTranslation();
  const {
    issue: { getIssueById },
  } = useIssueDetail();
  const { getUserDetails } = useMember();
  const { getProjectById } = useProject();
  const { areEstimateEnabledByProjectId } = useProjectEstimates();
  const { data: choices } = useAtlanteTaskChoices(workspaceSlug, projectId, issueId);
  const issue = getIssueById(issueId);
  if (!issue) return null;
  const project = getProjectById(projectId);
  const shooting = choices?.dates.some((date) => date.key === "riprese");
  const creator = getUserDetails(issue.created_by ?? "");
  const Row = AtlanteSheetDetailRow;

  return (
    <AtlanteSheetSection
      sectionKey="dettagli"
      icon={PropertiesOutline}
      title={t("atlante.sheet.details")}
      summary={
        compact ? undefined : t(shooting ? "atlante.sheet.details_summary_shooting" : "atlante.sheet.details_summary")
      }
      mode={mode}
      onToggle={() => setMode(mode === "chiusa" ? "aperta" : "chiusa")}
    >
      {/* In the order of the design: kind of work, dates, rule, materials, then the roles of the task. */}
      <AtlanteTaskChoices
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        issueId={issueId}
        disabled={disabled}
        parts={["work_type", "dates", "rule", "materials"]}
        Row={Row}
      />
      <AtlanteTaskChoices
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        issueId={issueId}
        disabled={disabled}
        parts={["roles"]}
        Row={Row}
      />
      {project?.module_view && (
        <Row icon={ModuleOutline} label={t("common.modules")}>
          <IssueModuleSelect
            className="w-full grow"
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            issueId={issueId}
            issueOperations={issueOperations}
            disabled={disabled}
          />
        </Row>
      )}
      {project?.cycle_view && (
        <Row icon={CyclesOutline} label={t("common.cycle")}>
          <IssueCycleSelect
            className="h-7.5 w-full grow"
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            issueId={issueId}
            issueOperations={issueOperations}
            disabled={disabled}
          />
        </Row>
      )}
      {areEstimateEnabledByProjectId(projectId) && (
        <Row icon={EstimateOutline} label={t("common.estimate")}>
          <EstimateSelect
            value={issue.estimate_point ?? undefined}
            onChange={(value: string | null) =>
              issueOperations.update(workspaceSlug, projectId, issueId, { estimate_point: value })
            }
            projectId={projectId}
            disabled={disabled}
            variant="select-ghost-md"
            placeholder={t("common.none")}
            tooltip
          />
        </Row>
      )}
      <Row icon={ParentOutline} label={t("atlante.sheet.parent")}>
        <IssueParentSelectRoot
          className="h-7.5 w-full grow"
          workspaceSlug={workspaceSlug}
          projectId={projectId}
          issueId={issueId}
          issueOperations={issueOperations}
          disabled={disabled}
        />
      </Row>
      <Row icon={RelationsOutline} label={t("atlante.sheet.relations")}>
        <div className="flex w-full flex-col gap-1">
          <RelationsCollapsibleContent
            workspaceSlug={workspaceSlug}
            issueId={issueId}
            disabled={disabled}
            issueServiceType={EIssueServiceType.ISSUES}
          />
          {!disabled && (
            <RelationActionButton
              issueId={issueId}
              disabled={disabled}
              issueServiceType={EIssueServiceType.ISSUES}
              customButton={
                <span className="flex h-7 items-center gap-1.5 px-2 text-body-xs-regular text-placeholder hover:text-secondary">
                  <AddOutline width={14} height={14} />
                  {t("atlante.sheet.add_relation")}
                </span>
              }
            />
          )}
        </div>
      </Row>
      <Row icon={LabelsOutline} label={t("common.labels")}>
        <IssueLabel workspaceSlug={workspaceSlug} projectId={projectId} issueId={issueId} disabled={disabled} />
      </Row>
      {creator && (
        <Row icon={UserOutline} label={t("atlante.sheet.created_by")}>
          <span className="flex items-center gap-2 px-2 text-body-xs-regular text-primary">
            <ButtonAvatars showTooltip userIds={creator.id} />
            {issue.created_at
              ? t("atlante.sheet.created_by_on", {
                  name: personName(creator),
                  ...dated("date", whenText(t, issue.created_at, false)),
                })
              : personName(creator)}
          </span>
        </Row>
      )}
    </AtlanteSheetSection>
  );
});

/** Storico: the automatic lines, never the comments. */
export const AtlanteSheetHistory = observer(function AtlanteSheetHistory(
  props: TSectionProps & { activityOperations: TCommentsOperations }
) {
  const { workspaceSlug, projectId, issueId, disabled, compact, mode, setMode, activityOperations } = props;
  const { t } = useTranslation();
  const {
    activity: { getActivitiesByIssueId, getActivityById },
  } = useIssueDetail();
  const all = (getActivitiesByIssueId(issueId) ?? [])
    .map((id) => getActivityById(id))
    .filter((activity): activity is TIssueActivity => !!activity && activity.field !== "comment");
  // A closing or a reopening is one line: Atlante's, not also Plane's "ha impostato la fase su" (pezzo 7).
  const hidden = closingTwins(all);
  const rows = all.filter((activity) => !hidden.has(activity.id));
  const last = rows.at(-1);
  const summary = last
    ? compact
      ? whenText(t, last.created_at, false)
      : t("atlante.sheet.history_last", { what: historyLine(t, last), when: whenText(t, last.created_at, false) })
    : undefined;

  return (
    <AtlanteSheetSection
      sectionKey="storico"
      icon={TimelineLayoutOutline}
      title={t("atlante.sheet.history")}
      count={rows.length}
      summary={summary}
      mode={mode}
      onToggle={() => setMode(mode === "chiusa" ? "aperta" : "chiusa")}
    >
      <IssueActivityCommentRoot
        projectId={projectId}
        workspaceSlug={workspaceSlug}
        isIntakeIssue={false}
        issueId={issueId}
        selectedFilters={[EActivityFilterType.ACTIVITY, EActivityFilterType.STATE, EActivityFilterType.ASSIGNEE]}
        activityOperations={activityOperations}
        disabled={disabled}
        sortOrder={E_SORT_ORDER.ASC}
      />
    </AtlanteSheetSection>
  );
});
