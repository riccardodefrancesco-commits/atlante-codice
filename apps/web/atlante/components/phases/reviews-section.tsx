/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef, useState } from "react";
import { observer } from "mobx-react";
import useSWR, { mutate as revalidate } from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import {
  ApproverOutline,
  AttachOutline,
  ChevronDownOutline,
  ChevronRightOutline,
  CircleDashedOutline,
  ClockOutline,
  CloseCircleOutline,
  TickCircleOutline,
  TickOutline,
} from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn, getFileURL, renderFormattedDateWithoutYear, renderFormattedTime } from "@plane/utils";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { atlantePhasesService, useAtlanteCanSeePhases, useAtlanteRefreshTask } from "@/atlante/hooks/use-phases";
import { reviewsKey, sheetKey } from "@/atlante/store/phase-refresh";
import { dated } from "@/atlante/text";
import { AtlanteSheetCount } from "@/atlante/components/task-sheet/section";
import type { TReviewsMode } from "@/atlante/reviews";
import {
  TYPED_REFERENCES,
  blockInProgress,
  initialMode,
  namesList,
  openBlockIds,
  referenceText,
  stillToLook,
  toDo,
} from "@/atlante/reviews";
import type {
  TAtlanteClientBlock,
  TAtlanteCorrection,
  TAtlanteInternalBlock,
  TAtlanteNewCorrection,
  TAtlanteReference,
  TAtlanteReviewAction,
  TAtlanteReviews,
} from "@/atlante/types";

type Props = {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  disabled: boolean;
  /** In the sheet of the task (screen 9) the sheet decides the mode and remembers the person's choice. */
  mode?: TReviewsMode;
  onModeChange?: (mode: TReviewsMode) => void;
  /** In the panel and on the phone the summaries are shorter. */
  compact?: boolean;
};

type TAct = (action: TAtlanteReviewAction, options?: { refresh?: boolean }) => Promise<boolean>;

// The colors of the two phases in the templates (project_templates.py): internal review and the client's OK.
const REVIEW_PHASE_COLOR = "#E5484D";
const CLIENT_PHASE_COLOR = "#8E4EC6";

const day = (value: string | null) => (value ? renderFormattedDateWithoutYear(value) : "");

/** Under the description of the task: every correction of the team and of the client, round by round, in
 * place of the chats (screen 10, requests 7 and 9). Closed, half open by itself while a round is in progress,
 * or open. */
export const AtlanteReviewsSection = observer(function AtlanteReviewsSection(props: Props) {
  const { workspaceSlug, projectId, issueId } = props;
  const { t } = useTranslation();
  const canSee = useAtlanteCanSeePhases(workspaceSlug, projectId);
  const refreshTask = useAtlanteRefreshTask();
  const { data, mutate } = useSWR(canSee && issueId ? reviewsKey(issueId) : null, () =>
    atlantePhasesService.getReviews(workspaceSlug, projectId, issueId)
  );
  // null: the section follows the round in progress; a choice of the person wins until the task changes.
  const [ownMode, setOwnMode] = useState<TReviewsMode | null>(null);
  const reviews = data?.reviews;
  if (!reviews) return null;
  const shown = props.mode ?? ownMode ?? initialMode(reviews);
  const setMode = (mode: TReviewsMode) => (props.onModeChange ? props.onModeChange(mode) : setOwnMode(mode));

  const act: TAct = async (action, { refresh = false } = {}) => {
    try {
      const next = await atlantePhasesService.reviewAction(workspaceSlug, projectId, issueId, action);
      await mutate(next, { revalidate: false });
      // "Passa a <fase dopo>" lights up when everybody has looked and every correction has its tick.
      void revalidate(sheetKey(issueId));
      if (refresh) await refreshTask(workspaceSlug, projectId, issueId);
      return true;
    } catch (error) {
      const message = (error as { error?: string } | undefined)?.error ?? "";
      setToast({ type: "error", title: t("atlante.reviews.error"), message });
      return false;
    }
  };

  return (
    <section
      className={cn("flex flex-col rounded-[10px] border border-subtle bg-surface-1", { "my-4": !props.onModeChange })}
      data-atlante="reviews"
      data-mode={shown}
    >
      <Header
        reviews={reviews}
        mode={shown}
        compact={props.compact}
        onToggle={() => setMode(shown === "chiusa" ? (blockInProgress(reviews) ? "mezza" : "aperta") : "chiusa")}
      />
      {shown === "mezza" && <HalfOpen {...props} reviews={reviews} act={act} onOpen={() => setMode("aperta")} />}
      {shown === "aperta" && <FullSection {...props} reviews={reviews} act={act} />}
    </section>
  );
});

function RoundBadge({ reviews, short }: { reviews: TAtlanteReviews; short?: boolean }) {
  const { t } = useTranslation();
  return (
    <span
      className={cn(
        "shrink-0 rounded-sm border border-subtle px-1.5 py-0.5 text-caption-sm-medium whitespace-nowrap",
        reviews.extra ? "bg-danger-subtle text-danger-primary" : "bg-surface-1 text-secondary"
      )}
    >
      {reviews.extra
        ? t("atlante.reviews.badge_extra", { number: reviews.extra_number })
        : reviews.round === 0
          ? t(short ? "atlante.reviews.badge_first_short" : "atlante.reviews.badge_first", {
              included: reviews.included,
            })
          : t(short ? "atlante.reviews.badge_short" : "atlante.reviews.badge", {
              round: reviews.round,
              included: reviews.included,
            })}
    </span>
  );
}

function Header({
  reviews,
  mode,
  compact,
  onToggle,
}: {
  reviews: TAtlanteReviews;
  mode: TReviewsMode;
  compact?: boolean;
  onToggle: () => void;
}) {
  const { t } = useTranslation();
  return (
    <button
      type="button"
      className={cn("flex min-h-12 w-full items-center gap-2 px-4 py-3 text-left", {
        "border-b border-subtle": mode === "aperta",
      })}
      onClick={onToggle}
      aria-expanded={mode !== "chiusa"}
      data-atlante="reviews-toggle"
    >
      <ApproverOutline width={16} height={16} className="shrink-0 text-secondary" />
      <span className="shrink-0 text-body-sm-semibold whitespace-nowrap text-primary">
        {t("atlante.reviews.title")}
      </span>
      {/* The round of the client, the same of the card and of the history: never how many blocks there are. */}
      <AtlanteSheetCount>
        {reviews.round === 0
          ? t("atlante.reviews.pill_first")
          : reviews.extra
            ? t("atlante.reviews.pill_extra", { number: reviews.extra_number })
            : t("atlante.reviews.pill_round", { round: reviews.round })}
      </AtlanteSheetCount>
      <span className="min-w-0 flex-1 truncate text-right text-caption-md-regular text-tertiary">
        {mode === "chiusa" && !compact && <ClosedLine reviews={reviews} />}
      </span>
      <RoundBadge reviews={reviews} short={compact} />
      {mode === "chiusa" ? (
        <ChevronRightOutline width={14} height={14} className="shrink-0 text-tertiary" />
      ) : (
        <ChevronDownOutline width={14} height={14} className="shrink-0 text-tertiary" />
      )}
    </button>
  );
}

/** "prima versione" before the client asked anything, then "giro 1", "giro 2", and "giro extra 1", "giro extra 2"
 * past the rounds of the contract: the same name as the card, the history and the Home (a round is a request for
 * changes of the client; the paid ones are numbered, Rick, 11 November). */
const roundName = (t: (key: string, params?: Record<string, unknown>) => string, round: number, extra: number) =>
  round === 0
    ? t("atlante.reviews.first_version")
    : extra > 0
      ? t("atlante.reviews.round_extra", { number: extra })
      : t("atlante.reviews.round_name", { round });

/** Closed: one line says where the round is. */
function ClosedLine({ reviews }: { reviews: TAtlanteReviews }) {
  const { t } = useTranslation();
  const block = blockInProgress(reviews) ?? reviews.blocks[0];
  if (block.kind === "interna") {
    const required = block.reviewers.length;
    if (block.open && block.seen < required)
      return (
        <>
          {t("atlante.reviews.line_internal", {
            name: roundName(t, block.round, block.extra_number),
            seen: block.seen,
            required,
          })}
        </>
      );
    return (
      <>
        {t("atlante.reviews.line_internal_summary", {
          name: roundName(t, block.round, block.extra_number),
          what: correctionsSummary(t, block.corrections),
        })}
      </>
    );
  }
  return (
    <>
      {t("atlante.reviews.line_client", {
        name: clientRoundName(t, block),
        what: correctionsSummary(t, block.corrections),
      })}
    </>
  );
}

type TT = ReturnType<typeof useTranslation>["t"];

/** The round a request of the client started: "giro 1", "giro extra 1"; a micro fix has no round. */
const clientRoundName = (t: TT, block: TAtlanteClientBlock) =>
  block.counts ? roundName(t, block.round, block.extra_number) : t("atlante.reviews.micro_name");

/** "3 correzioni, tutte fatte", "2 correzioni, 1 da fare", "nessuna correzione". */
function correctionsSummary(t: TT, corrections: TAtlanteCorrection[]) {
  const count = corrections.length;
  const open = toDo(corrections);
  if (count === 0) return t("atlante.reviews.none");
  if (open === 0) return count === 1 ? t("atlante.reviews.all_done_one") : t("atlante.reviews.all_done", { count });
  if (open === count) return count === 1 ? t("atlante.reviews.todo_one") : t("atlante.reviews.todo", { count });
  return t("atlante.reviews.some_todo", { count, open });
}

/** Half open: who has to look, who has looked, what is missing; corrections and older rounds folded. */
function HalfOpen({
  reviews,
  act,
  onOpen,
  disabled,
}: Props & { reviews: TAtlanteReviews; act: TAct; onOpen: () => void }) {
  const { t } = useTranslation();
  const block = blockInProgress(reviews);
  if (!block) return null;
  const open = toDo(block.corrections);
  const previous = reviews.blocks.length - 1;
  return (
    <div className="flex flex-col gap-3 px-4 pb-3">
      {block.kind === "interna" ? (
        <>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <BlockTitle block={block} />
            <div className="flex flex-wrap items-center gap-3">
              {block.reviewers.map((person) => (
                <span key={person.id} className="flex items-center gap-1.5 text-body-xs-regular text-primary">
                  <ButtonAvatars showTooltip={false} userIds={person.id} size="sm" />
                  {person.name}
                  <span className="flex items-center gap-1 text-caption-sm-regular text-tertiary">
                    {person.seen_at ? <TickOutline width={12} height={12} /> : <ClockOutline width={12} height={12} />}
                    {person.seen_at ? t("atlante.reviews.seen_short") : t("atlante.reviews.to_look_short")}
                  </span>
                </span>
              ))}
              {reviews.me.can_mark_seen && !disabled && <MarkSeen act={act} />}
            </div>
          </div>
          <WhoCorrects block={block} />
        </>
      ) : (
        <ClientTitle block={block} reviews={reviews} act={act} disabled={disabled} />
      )}
      <div className="flex flex-wrap items-center gap-4 text-body-xs-regular text-secondary">
        {open > 0 && (
          <button type="button" className="flex items-center gap-1 hover:text-primary" onClick={onOpen}>
            <ChevronRightOutline width={12} height={12} />
            {open === 1 ? t("atlante.reviews.todo_one") : t("atlante.reviews.todo", { count: open })}
          </button>
        )}
        {previous > 0 && (
          <button type="button" className="flex items-center gap-1 hover:text-primary" onClick={onOpen}>
            <ChevronRightOutline width={12} height={12} />
            {previous === 1 ? t("atlante.reviews.previous_one") : t("atlante.reviews.previous", { count: previous })}
          </button>
        )}
        <button
          type="button"
          className="ml-auto text-accent-primary hover:underline"
          onClick={onOpen}
          data-atlante="reviews-open-all"
        >
          {t("atlante.reviews.open_all")}
        </button>
      </div>
    </div>
  );
}

function MarkSeen({ act }: { act: TAct }) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  return (
    <Button
      variant="primary"
      size="sm"
      stretch="auto"
      loading={busy}
      onClick={async () => {
        setBusy(true);
        await act({ azione: "visto" }, { refresh: true });
        setBusy(false);
      }}
      label={t("atlante.reviews.mark_seen")}
      data-atlante="reviews-mark-seen"
    />
  );
}

function BlockTitle({ block }: { block: TAtlanteInternalBlock }) {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-2">
      <span className="h-3 w-3 shrink-0 rounded-full border-2" style={{ borderColor: REVIEW_PHASE_COLOR }} />
      <span className="text-body-xs-medium text-primary">
        {t("atlante.reviews.internal_title", { name: roundName(t, block.round, block.extra_number) })}
      </span>
      <span className="text-caption-sm-regular text-tertiary">
        {t("atlante.reviews.since", dated("date", day(block.date)))}
      </span>
    </span>
  );
}

/** Yellow while someone has still to look, green when all of them have: who corrects can start. */
function WhoCorrects({ block }: { block: TAtlanteInternalBlock }) {
  const { t } = useTranslation();
  if (!block.open || block.reviewers.length === 0) return null;
  const fixers = namesList(block.fixers.map((person) => person.name)) || t("atlante.reviews.fixers_fallback");
  const many = block.fixers.length > 1;
  if (block.all_seen_at) {
    const count = block.corrections.length;
    return (
      <div className="flex items-start gap-2 rounded-md bg-success-subtle px-3 py-2 text-body-xs-regular text-success-primary">
        <TickCircleOutline width={14} height={14} className="mt-0.5 shrink-0" />
        {count === 0
          ? t("atlante.reviews.all_seen_none")
          : t(many ? "atlante.reviews.all_seen_many" : "atlante.reviews.all_seen", {
              fixers,
              count,
            })}
      </div>
    );
  }
  const missing = namesList(stillToLook(block).map((person) => person.name));
  return (
    <div
      className="flex items-start gap-2 rounded-md bg-warning-subtle px-3 py-2 text-body-xs-regular text-warning-primary"
      data-atlante="reviews-waiting"
    >
      <ClockOutline width={14} height={14} className="mt-0.5 shrink-0" />
      {t(many ? "atlante.reviews.waiting_many" : "atlante.reviews.waiting", { fixers, missing })}
    </div>
  );
}

/** Open: the round in progress with its corrections and the field to add them, then the older rounds. */
function FullSection(props: Props & { reviews: TAtlanteReviews; act: TAct }) {
  const { reviews } = props;
  const [unfolded, setUnfolded] = useState(() => openBlockIds(reviews));
  const toggle = (id: string) =>
    setUnfolded((before) => {
      const next = new Set(before);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  return (
    <div className="flex flex-col">
      {reviews.blocks.map((block, index) => (
        <div key={block.id} className={cn("px-4 py-3", { "border-t border-subtle": index > 0 })}>
          {block.kind === "interna" ? (
            <InternalBlock
              {...props}
              block={block}
              unfolded={unfolded.has(block.id) || block.open}
              onToggle={() => toggle(block.id)}
            />
          ) : (
            <ClientBlock {...props} block={block} unfolded={unfolded.has(block.id)} onToggle={() => toggle(block.id)} />
          )}
        </div>
      ))}
    </div>
  );
}

function Fold({ unfolded, onToggle, disabled }: { unfolded: boolean; onToggle: () => void; disabled?: boolean }) {
  if (disabled) return null;
  return (
    <button type="button" className="shrink-0 text-tertiary hover:text-primary" onClick={onToggle}>
      {unfolded ? <ChevronDownOutline width={14} height={14} /> : <ChevronRightOutline width={14} height={14} />}
    </button>
  );
}

function InternalBlock(
  props: Props & {
    reviews: TAtlanteReviews;
    block: TAtlanteInternalBlock;
    act: TAct;
    unfolded: boolean;
    onToggle: () => void;
  }
) {
  const { reviews, block, act, unfolded, onToggle, disabled } = props;
  const { t } = useTranslation();
  const required = block.reviewers.length;
  if (!unfolded) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <Fold unfolded={false} onToggle={onToggle} />
        <BlockTitle block={block} />
        <span className="text-caption-sm-regular text-tertiary">
          {t("atlante.reviews.summary_internal", {
            names:
              namesList(block.reviewers.filter((r) => r.seen_at).map((r) => r.name)) || t("atlante.reviews.nobody"),
            what: correctionsSummary(t, block.corrections),
          })}
        </span>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-3" data-atlante="reviews-internal">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-2">
          <Fold unfolded onToggle={onToggle} disabled={block.open} />
          <BlockTitle block={block} />
        </span>
        <span className="flex items-center gap-2 text-caption-sm-regular text-secondary">
          {t("atlante.reviews.seen_count", { seen: block.seen, required })}
          <span className="h-1.5 w-16 overflow-hidden rounded-full bg-layer-3">
            <span
              className="block h-full rounded-full bg-accent-primary"
              style={{ width: `${required ? (block.seen / required) * 100 : 0}%` }}
            />
          </span>
        </span>
      </div>
      <div className="flex flex-col divide-y divide-subtle">
        {block.reviewers.map((person) => (
          <div key={person.id} className="flex flex-wrap items-center gap-3 py-2">
            <span className="flex w-32 items-center gap-2 text-body-xs-medium text-primary">
              <ButtonAvatars showTooltip={false} userIds={person.id} size="sm" />
              {person.name}
            </span>
            {person.seen_at ? (
              <span className="flex items-center gap-1 rounded-sm bg-success-subtle px-1.5 py-0.5 text-caption-sm-medium text-success-primary">
                <TickOutline width={12} height={12} />
                {t("atlante.reviews.seen_on", {
                  ...dated("date", day(person.seen_at)),
                  time: renderFormattedTime(person.seen_at),
                })}
              </span>
            ) : (
              <span className="flex items-center gap-1 rounded-sm border border-subtle px-1.5 py-0.5 text-caption-sm-medium text-secondary">
                <ClockOutline width={12} height={12} />
                {t("atlante.reviews.to_look")}
              </span>
            )}
            <span className="ml-auto text-caption-sm-regular text-secondary">
              {person.id === reviews.me.id && reviews.me.can_mark_seen && block.open && !disabled ? (
                <MarkSeen act={act} />
              ) : person.corrections ? (
                person.corrections === 1 ? (
                  t("atlante.reviews.corrections_one")
                ) : (
                  t("atlante.reviews.corrections", { count: person.corrections })
                )
              ) : null}
            </span>
          </div>
        ))}
      </div>
      <WhoCorrects block={block} />
      <Corrections {...props} corrections={block.corrections} current={block.current} />
    </div>
  );
}

function ClientTitle({
  block,
  reviews,
  act,
  disabled,
}: {
  block: TAtlanteClientBlock;
  reviews: TAtlanteReviews;
  act: TAct;
  disabled: boolean;
}) {
  const { t } = useTranslation();
  const [busy, setBusy] = useState(false);
  const change = !block.counts
    ? t("atlante.reviews.change_micro")
    : block.extra
      ? t("atlante.reviews.change_extra", { number: block.extra_number })
      : t("atlante.reviews.change_round", { file: block.new_round });
  return (
    <span className="flex flex-wrap items-center gap-2">
      <CircleDashedOutline width={14} height={14} className="shrink-0" style={{ color: CLIENT_PHASE_COLOR }} />
      <span className="text-body-xs-medium text-primary">
        {block.counts
          ? t("atlante.reviews.client_title", { name: roundName(t, block.round, block.extra_number) })
          : t("atlante.reviews.client_micro_title")}
      </span>
      <span
        className={cn(
          "rounded-sm border border-subtle px-1.5 py-0.5 text-caption-sm-medium",
          block.extra && block.counts ? "bg-danger-subtle text-danger-primary" : "text-secondary"
        )}
        data-atlante="reviews-change"
      >
        {change}
      </span>
      {block.latest && reviews.me.can_change_type && !disabled && (
        <button
          type="button"
          className="text-caption-sm-medium text-accent-primary hover:underline disabled:opacity-50"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            await act({ azione: "cambia", conta: !block.counts }, { refresh: true });
            setBusy(false);
          }}
          title={block.counts ? t("atlante.reviews.change_to_micro") : t("atlante.reviews.change_to_round")}
          data-atlante="reviews-change-type"
        >
          {t("atlante.reviews.change")}
        </button>
      )}
    </span>
  );
}

function ClientBlock(
  props: Props & {
    reviews: TAtlanteReviews;
    block: TAtlanteClientBlock;
    act: TAct;
    unfolded: boolean;
    onToggle: () => void;
  }
) {
  const { reviews, block, act, unfolded, onToggle, disabled } = props;
  const { t } = useTranslation();
  const recorded = t("atlante.reviews.recorded", { date: day(block.date), who: block.recorded_by ?? "" });
  return (
    <div className="flex flex-col gap-2.5" data-atlante="reviews-client">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="flex items-center gap-2">
          <Fold unfolded={unfolded} onToggle={onToggle} />
          <ClientTitle block={block} reviews={reviews} act={act} disabled={disabled} />
        </span>
        <span className="text-caption-sm-regular text-tertiary">
          {unfolded ? recorded : `${recorded} · ${correctionsSummary(t, block.corrections)}`}
        </span>
      </div>
      {unfolded && (
        <div className="ml-6 flex flex-col gap-2.5">
          {block.note && (
            <div className="rounded-sm border-l-2 border-subtle bg-layer-1 px-3 py-2 text-body-xs-regular text-secondary">
              “{block.note}”
            </div>
          )}
          <Corrections {...props} corrections={block.corrections} current={block.current} />
        </div>
      )}
    </div>
  );
}

function Corrections(
  props: Props & { reviews: TAtlanteReviews; act: TAct; corrections: TAtlanteCorrection[]; current: boolean }
) {
  const { reviews, act, corrections, current, disabled } = props;
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-1">
      {current && corrections.length > 0 && (
        <span className="text-caption-sm-regular text-secondary">
          {t("atlante.reviews.this_round", { count: corrections.length })}
        </span>
      )}
      {corrections.map((row) => (
        <CorrectionRow key={row.id} row={row} kind={reviews.reference} act={act} disabled={disabled} />
      ))}
      {current && !disabled && <AddCorrection {...props} />}
    </div>
  );
}

function ReferenceChip({ kind, row }: { kind: TAtlanteReference; row: TAtlanteCorrection }) {
  if (row.attachment)
    return (
      <a
        href={getFileURL(row.attachment.url)}
        target="_blank"
        rel="noopener noreferrer"
        className="flex shrink-0 items-center gap-1 rounded-sm border border-subtle px-1.5 py-0.5 text-caption-sm-regular text-secondary hover:text-primary"
        onClick={(event) => event.stopPropagation()}
      >
        <AttachOutline width={12} height={12} />
        {row.attachment.name}
      </a>
    );
  if (!row.reference) return null;
  return (
    <code className="font-mono shrink-0 rounded-sm bg-layer-1 px-1.5 py-0.5 text-caption-sm-regular text-secondary">
      {referenceText(kind, row.reference)}
    </code>
  );
}

function CorrectionRow({
  row,
  kind,
  act,
  disabled,
}: {
  row: TAtlanteCorrection;
  kind: TAtlanteReference;
  act: TAct;
  disabled: boolean;
}) {
  const { t } = useTranslation();
  const done = !!row.done_at;
  const who = row.done_by ?? row.author;
  return (
    <div className="flex items-start gap-2.5 py-1.5" data-atlante="reviews-correction">
      <span className="mt-0.5 shrink-0">
        <Checkbox
          checked={done}
          disabled={disabled}
          onCheckedChange={(checked) => void act({ azione: "fatta", correzione: row.id, fatta: checked })}
          aria-label={row.text}
        />
      </span>
      <ReferenceChip kind={kind} row={row} />
      <span
        className={cn(
          "min-w-0 flex-1 text-body-xs-regular break-words",
          done ? "text-tertiary line-through" : "text-primary"
        )}
      >
        {row.text}
      </span>
      {done && row.done_by && (
        <span className="shrink-0 text-caption-sm-regular text-tertiary">
          {t("atlante.reviews.done_by", { who: row.done_by.name, ...dated("date", day(row.done_at)) })}
        </span>
      )}
      {who && <ButtonAvatars showTooltip={false} userIds={who.id} size="sm" />}
    </div>
  );
}

const PLACEHOLDERS: Record<string, string> = {
  minuto: "0:00",
  slide: "atlante.reviews.ref_slide",
  pagina: "atlante.reviews.ref_page",
  elemento: "atlante.reviews.ref_element",
};

/** The field to add a correction to the round in progress: the reference fits the kind of work (screen 10). */
function AddCorrection({
  workspaceSlug,
  projectId,
  issueId,
  reviews,
  act,
}: Props & { reviews: TAtlanteReviews; act: TAct }) {
  const { t } = useTranslation();
  const [text, setText] = useState("");
  const [reference, setReference] = useState("");
  const [busy, setBusy] = useState(false);
  const image = useMarkedImage(workspaceSlug, projectId, issueId);
  const kind = reviews.reference;
  const typed = TYPED_REFERENCES.includes(kind);

  const send = async () => {
    if (!text.trim()) return;
    setBusy(true);
    const item: TAtlanteNewCorrection = { testo: text, riferimento: typed ? reference : undefined };
    if (image.attachment) item.allegato = image.attachment.id;
    if (await act({ azione: "correzione", ...item })) {
      setText("");
      setReference("");
      image.clear();
    }
    setBusy(false);
  };

  return (
    <div className="mt-1 flex flex-wrap items-center gap-2" data-atlante="reviews-add">
      {typed && kind && (
        <input
          className="font-mono w-24 rounded-md border border-subtle bg-surface-1 px-2 py-1.5 text-caption-sm-regular text-primary outline-none focus:border-accent-strong"
          value={reference}
          onChange={(event) => setReference(event.target.value)}
          placeholder={kind === "minuto" ? PLACEHOLDERS.minuto : t(PLACEHOLDERS[kind])}
          aria-label={t("atlante.reviews.reference_label")}
          maxLength={60}
        />
      )}
      <input
        className="min-w-40 flex-1 rounded-md border border-subtle bg-surface-1 px-2 py-1.5 text-body-xs-regular text-primary outline-none focus:border-accent-strong"
        value={text}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") void send();
        }}
        placeholder={t("atlante.reviews.add_placeholder")}
        aria-label={t("atlante.reviews.add_label")}
        maxLength={1000}
      />
      <MarkedImagePicker image={image} />
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        loading={busy}
        disabled={!text.trim() || image.uploading}
        onClick={() => void send()}
        label={t("atlante.reviews.add")}
      />
    </div>
  );
}

/** The paperclip: the image with the marks becomes an attachment of the task, linked to the correction. */
export function useMarkedImage(workspaceSlug: string, projectId: string, issueId: string) {
  const { t } = useTranslation();
  const {
    attachment: { createAttachment },
  } = useIssueDetail();
  const input = useRef<HTMLInputElement>(null);
  const [attachment, setAttachment] = useState<{ id: string; name: string } | null>(null);
  const [uploading, setUploading] = useState(false);

  const pick = async (file: File | undefined) => {
    if (!file) return;
    setUploading(true);
    try {
      const uploaded = await createAttachment(workspaceSlug, projectId, issueId, file);
      setAttachment({ id: uploaded.id, name: file.name });
    } catch {
      setToast({ type: "error", title: t("atlante.reviews.attach_error") });
    } finally {
      setUploading(false);
      if (input.current) input.current.value = "";
    }
  };

  return { attachment, uploading, input, pick, clear: () => setAttachment(null) };
}

export function MarkedImagePicker({ image }: { image: ReturnType<typeof useMarkedImage> }) {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-1">
      <input
        ref={image.input}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(event) => void image.pick(event.target.files?.[0])}
      />
      {image.attachment ? (
        <span className="flex items-center gap-1 rounded-sm border border-subtle px-1.5 py-0.5 text-caption-sm-regular text-secondary">
          <AttachOutline width={12} height={12} />
          <span className="max-w-32 truncate">{image.attachment.name}</span>
          <button type="button" onClick={image.clear} aria-label={t("atlante.reviews.attach_remove")}>
            <CloseCircleOutline width={12} height={12} />
          </button>
        </span>
      ) : (
        <button
          type="button"
          className="rounded-sm p-1 text-tertiary hover:bg-layer-1 hover:text-primary disabled:opacity-50"
          onClick={() => image.input.current?.click()}
          disabled={image.uploading}
          title={t("atlante.reviews.attach")}
          aria-label={t("atlante.reviews.attach")}
        >
          <AttachOutline width={16} height={16} />
        </button>
      )}
    </span>
  );
}
