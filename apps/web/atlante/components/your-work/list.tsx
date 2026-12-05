/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { HourglassOutline, PropertiesOutline, StartDateOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { cn } from "@plane/utils";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { AtlanteUrgencyBadge } from "@/atlante/components/phases/urgency-select";
import { ClientSquare, DueChip, PhaseChip, PropertyChip, shortDate } from "@/atlante/components/home/shared";
import { usePendingPasses } from "@/atlante/components/home/use-pending-passes";
import type { TPendingPass } from "@/atlante/components/home/use-pending-passes";
import { DoneButton, DoneCircle } from "@/atlante/components/home/work-row";
import { usePlaneFilters } from "@/atlante/hooks/use-plane-filters";
import { atlanteHomeService } from "@/atlante/services/home.service";
import type { TAtlanteWorkRow } from "@/atlante/types";
import { COLUMN_WIDTH, FIRST_COLUMNS, YOUR_WORK_COLUMNS, yourWorkOptions } from "@/atlante/your-work-options";
import type { TYourWorkColumn } from "@/atlante/your-work-options";

// The done ones of the month: the first three, then "Mostra le altre N".
const DONE_SHOWN = 3;
const MENU_WIDTH = 40;

export const yourWorkKey = (userId: string) => `ATLANTE_YOUR_WORK_${userId}`;

type TShownColumn = TYourWorkColumn | "titolo";

const beforeTitle = (column: TYourWorkColumn) => column === "fatto" || column === "codice";

/** The columns on, in their order, with Titolo always there after Fatto and Codice. */
function shownColumns(columns: TYourWorkColumn[]): TShownColumn[] {
  const on = YOUR_WORK_COLUMNS.filter((column) => columns.includes(column));
  return [...on.filter(beforeTitle), "titolo", ...on.filter((column) => !beforeTitle(column))];
}

/** Titolo keeps at least this much: on a narrow screen the list scrolls sideways instead of squeezing it. */
const TITLE_MIN = 220;

/** The width under which the list scrolls: the columns, the title, the menu, the gaps and the padding of a row. */
function minWidthOf(columns: TShownColumn[]): number {
  const fixed = columns.reduce((sum, column) => sum + (column === "titolo" ? TITLE_MIN : COLUMN_WIDTH[column]), 0);
  return fixed + MENU_WIDTH + 8 * columns.length + 14 + 8;
}

/** Titolo takes the rest; the other columns are always as wide (regole_home). */
function gridOf(columns: TShownColumn[]): string {
  return [
    ...columns.map((column) => (column === "titolo" ? "minmax(0,1fr)" : `${COLUMN_WIDTH[column]}px`)),
    `${MENU_WIDTH}px`,
  ].join(" ");
}

/** "Colonne da vedere": the person's choice, for them only. */
const ColumnsMenu = observer(function ColumnsMenu() {
  const { t } = useTranslation();
  const choice = (column: TYourWorkColumn) => (
    <Checkbox
      key={column}
      label={t(`atlante.your_work.columns.${column}`)}
      checked={yourWorkOptions.columns.includes(column)}
      onCheckedChange={() => yourWorkOptions.toggleColumn(column)}
    />
  );
  return (
    <Popover>
      <PopoverTrigger
        render={
          <button
            type="button"
            className="flex size-6 items-center justify-center rounded-md text-secondary hover:bg-layer-transparent-hover"
            aria-label={t("atlante.your_work.columns.title")}
            data-atlante="your-work-columns"
          />
        }
      >
        <PropertiesOutline width={14} height={14} />
      </PopoverTrigger>
      <PopoverContent variant="rich" side="bottom" align="end">
        <PopoverBody>
          <div className="flex w-[236px] flex-col gap-1.5" data-atlante="your-work-columns-menu">
            <span className="text-caption-md-semibold text-tertiary">{t("atlante.your_work.columns.title")}</span>
            {FIRST_COLUMNS.map(choice)}
            <span className="my-0.5 border-t border-subtle" />
            {YOUR_WORK_COLUMNS.filter((column) => !FIRST_COLUMNS.includes(column)).map(choice)}
            <span className="my-0.5 border-t border-subtle" />
            <span className="text-caption-md-regular text-tertiary">{t("atlante.your_work.columns.note")}</span>
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
});

function Cell({
  column,
  row,
  pending,
  onOpen,
  onPass,
}: {
  column: TYourWorkColumn;
  row: TAtlanteWorkRow;
  pending?: TPendingPass;
  onOpen: (row: TAtlanteWorkRow) => void;
  onPass: (row: TAtlanteWorkRow) => void;
}) {
  const done = row.part === "fatta" || !!pending;
  switch (column) {
    case "fatto":
      if (done) return <DoneCircle />;
      if (row.part === "arrivo")
        // On its way: still someone else's, a later phase is yours.
        return (
          <span className="flex size-[18px] items-center justify-center rounded-full border-[1.5px] border-dashed border-strong-1 text-tertiary">
            <HourglassOutline width={10} height={10} />
          </span>
        );
      return <DoneButton row={row} onOpen={onOpen} onPass={onPass} />;
    case "codice":
      return <span className="font-mono text-caption-md-regular text-tertiary">{row.code}</span>;
    case "cliente":
      return (
        <span
          className={cn(
            "flex min-w-0 items-center gap-1.5 text-body-xs-regular",
            done ? "text-tertiary" : "text-secondary"
          )}
        >
          <ClientSquare color={row.client?.color} />
          <span className="truncate">{row.client?.name ?? ""}</span>
        </span>
      );
    case "fase":
      return <PhaseChip phase={pending ? { ...row.phase, name: pending.next } : row.phase} />;
    case "consegna":
      return done ? null : <DueChip due={row.due} late={row.late} />;
    case "pubblicazione":
      return row.published ? (
        <PropertyChip>
          <StartDateOutline width={12} height={12} />
          {shortDate(row.published)}
        </PropertyChip>
      ) : null;
    case "urgenza":
      return <AtlanteUrgencyBadge priority={row.priority} short />;
    case "progetto":
      return <span className="truncate text-body-xs-regular text-secondary">{row.project_name}</span>;
    case "esecutore":
      return row.executor_ids.length ? <ButtonAvatars showTooltip userIds={row.executor_ids} size="sm" /> : null;
    case "etichette":
      return (
        <span className="flex min-w-0 items-center gap-1">
          {row.labels.slice(0, 2).map((label) => (
            <PropertyChip key={label.name} className="min-w-0">
              <span className="size-1.5 shrink-0 rounded-full" style={{ backgroundColor: label.color }} />
              <span className="truncate">{label.name}</span>
            </PropertyChip>
          ))}
        </span>
      );
    default:
      return null;
  }
}

const Row = observer(function Row(props: {
  row: TAtlanteWorkRow;
  grid: string;
  pending?: TPendingPass;
  onOpen: (row: TAtlanteWorkRow) => void;
  onPass: (row: TAtlanteWorkRow) => void;
}) {
  const { row, grid, pending, onOpen, onPass } = props;
  const done = row.part === "fatta" || !!pending;
  const cells = shownColumns(yourWorkOptions.columns).map((column) =>
    column === "titolo" ? (
      <button
        key="titolo"
        type="button"
        className="flex min-w-0 items-center gap-2 text-left"
        onClick={() => onOpen(row)}
      >
        <span className={cn("truncate text-body-sm-medium", done ? "text-tertiary" : "text-primary")}>{row.title}</span>
        {/* "Urgente" always next to the title, also with the column Urgenza off. */}
        {row.priority === "urgent" && !done && <AtlanteUrgencyBadge priority="urgent" short />}
      </button>
    ) : (
      <span key={column} className="flex min-w-0 items-center">
        <Cell column={column} row={row} pending={pending} onOpen={onOpen} onPass={onPass} />
      </span>
    )
  );
  return (
    <div
      className="grid h-11 items-center gap-x-2 border-t border-subtle pr-2 pl-3.5"
      style={{ gridTemplateColumns: grid }}
      data-atlante="your-work-row"
      data-part={pending ? "fatta" : row.part}
    >
      {cells}
      <span />
    </div>
  );
});

/** Il tuo lavoro, list view (screen 3): every task where the person has a part, by week of delivery, then the
 * ones finished this month. */
export const AtlanteYourWorkList = observer(function AtlanteYourWorkList(props: {
  workspaceSlug: string;
  userId: string;
}) {
  const { workspaceSlug, userId } = props;
  const { t } = useTranslation();
  const { setPeekIssue } = useIssueDetail();
  const [allDone, setAllDone] = useState(false);
  useEffect(() => yourWorkOptions.load(userId), [userId]);
  const filters = usePlaneFilters(EIssuesStoreType.PROFILE);
  const { data, mutate } = useSWR(workspaceSlug && userId ? [yourWorkKey(userId), filters] : null, () =>
    atlanteHomeService.getYourWork(workspaceSlug, userId, filters)
  );
  const refresh = useCallback(() => void mutate(), [mutate]);
  const { pending, start } = usePendingPasses(workspaceSlug, refresh);
  if (!data) return null;

  const columns = shownColumns(yourWorkOptions.columns);
  const grid = gridOf(columns);
  const open = (row: TAtlanteWorkRow) => setPeekIssue({ workspaceSlug, projectId: row.project_id, issueId: row.id });
  const rows = data.rows.filter((row) => yourWorkOptions.showComing || row.part !== "arrivo");
  const doneRows = [
    ...Object.values(pending).map((item) => item.row),
    ...data.done.rows.filter((row) => !pending[row.id]),
  ];
  const shownDone = allDone ? doneRows : doneRows.slice(0, DONE_SHOWN);
  const headers = columns.map((column) => (
    <span key={column} className="truncate">
      {column === "fatto" ? "" : t(`atlante.your_work.columns.${column}`)}
    </span>
  ));

  return (
    <div className="px-6 pt-5 pb-10" data-atlante="your-work">
      <div className="overflow-x-auto overflow-y-hidden rounded-[10px] border border-subtle bg-surface-1">
        <div className="flex flex-col" style={{ minWidth: minWidthOf(columns) }}>
          <div
            className="grid h-9 items-center gap-x-2 bg-layer-1 pr-2 pl-3.5 text-caption-md-medium text-tertiary"
            style={{ gridTemplateColumns: grid }}
          >
            {headers}
            <span className="flex justify-end">
              <ColumnsMenu />
            </span>
          </div>
          {data.groups.map((group) => {
            const inside = rows.filter((row) => row.group === group.key && !pending[row.id]);
            if (!inside.length) return null;
            return (
              <div key={group.key} data-atlante="your-work-group" data-group={group.key}>
                <div className="flex h-9 items-center gap-2 border-t border-subtle bg-surface-2 px-3.5 text-caption-md-semibold text-secondary">
                  {group.label}
                  <span className="font-normal text-tertiary">{inside.length}</span>
                </div>
                {inside.map((row) => (
                  <Row key={row.id} row={row} grid={grid} onOpen={open} onPass={start} />
                ))}
              </div>
            );
          })}
          {yourWorkOptions.showDone && (data.done.count > 0 || doneRows.length > 0) && (
            <div data-atlante="your-work-group" data-group="fatte">
              <div className="flex h-9 items-center gap-2 border-t border-subtle bg-surface-2 px-3.5 text-caption-md-semibold text-success-primary">
                <DoneCircle />
                {data.done.label}
                <span className="font-normal text-tertiary">
                  {t("atlante.your_work.done_count", {
                    count: Math.max(data.done.count, doneRows.length),
                    previous: data.done.previous_label,
                    previous_count: data.done.previous_count,
                  })}
                </span>
              </div>
              {shownDone.map((row) => (
                <Row key={row.id} row={row} grid={grid} pending={pending[row.id]} onOpen={open} onPass={start} />
              ))}
              {!allDone && doneRows.length > DONE_SHOWN && (
                <button
                  type="button"
                  className="flex h-9 w-full items-center border-t border-subtle px-3.5 text-left text-caption-md-regular text-tertiary hover:bg-layer-transparent-hover"
                  onClick={() => setAllDone(true)}
                >
                  {t("atlante.your_work.more_done", { count: doneRows.length - DONE_SHOWN })}
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
});

/** In "Visualizza" of the profile page: the tasks on the way and the done ones, shown or not. */
export const AtlanteYourWorkDisplayOptions = observer(function AtlanteYourWorkDisplayOptions({
  userId,
}: {
  userId: string;
}) {
  const { t } = useTranslation();
  useEffect(() => yourWorkOptions.load(userId), [userId]);
  return (
    <div className="flex flex-col gap-2 border-t border-subtle px-2 py-2" data-atlante="your-work-display">
      <Checkbox
        label={t("atlante.your_work.show_coming")}
        checked={yourWorkOptions.showComing}
        onCheckedChange={(checked) => yourWorkOptions.setShowComing(Boolean(checked))}
      />
      <Checkbox
        label={t("atlante.your_work.show_done")}
        checked={yourWorkOptions.showDone}
        onCheckedChange={(checked) => yourWorkOptions.setShowDone(Boolean(checked))}
      />
    </div>
  );
});
