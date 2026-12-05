/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { ChevronDownOutline, ChevronRightOutline, StartDateOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { DueChip, PhaseChip, shortDate } from "@/atlante/components/home/shared";
import type { TSferaOptions } from "@/atlante/sfera-options";
import type { TAtlanteBoardIssue } from "@/atlante/types";
import type { TBoardRow } from "./board";
import { isLate } from "@/atlante/sfera";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";

/** After six rows of a group: "Mostra le altre N". */
const GROUP_ROWS = 6;

/** The name a person is called by: the first name, otherwise Plane's display name. */
export function nameOf(person: { first_name?: string; display_name: string }): string {
  return person.first_name || person.display_name;
}

export const Person = observer(function Person({ id }: { id: string | undefined }) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const person = id ? getUserDetails(id) : undefined;
  if (!person) return <span className="text-body-sm-regular text-placeholder">{t("atlante.sfera.nobody")}</span>;
  return (
    <span className="flex min-w-0 items-center gap-1.5">
      <AtlantePersonAvatar id={id} />
      <span className="truncate text-body-sm-regular">{nameOf(person)}</span>
    </span>
  );
});

/** The phase of a task as in the rows of the Home: its icon and its name. */
export const Phase = observer(function Phase({ issue }: { issue: TAtlanteBoardIssue }) {
  const { getStateById } = useProjectState();
  const state = getStateById(issue.state_id);
  if (!state) return null;
  return (
    <PhaseChip
      phase={{
        state_id: state.id,
        name: state.name,
        color: state.color,
        group: state.group,
        key: null,
        client_phase: false,
      }}
    />
  );
});

export function Published({ day }: { day: string | null | undefined }) {
  const { t } = useTranslation();
  if (!day) return <span className="text-body-sm-regular text-placeholder">{t("atlante.sfera.list.none")}</span>;
  return (
    <span className="inline-flex items-center gap-1 text-body-sm-regular text-secondary">
      <StartDateOutline width={13} height={13} className="text-tertiary" />
      {shortDate(day)}
    </span>
  );
}

export function useCode() {
  const { getProjectIdentifierById } = useProject();
  return (issue: TAtlanteBoardIssue) => `${getProjectIdentifierById(issue.project_id) ?? ""}-${issue.sequence_id}`;
}

const GRID = "grid-cols-[78px_minmax(0,1fr)_200px_150px_120px_130px]";

const Group = observer(function Group(props: {
  row: TBoardRow;
  options: TSferaOptions;
  today: string;
  onOpen: (issue: TAtlanteBoardIssue) => void;
  compact: boolean;
}) {
  const { row, options, today, onOpen, compact } = props;
  const { t } = useTranslation();
  const code = useCode();
  const [all, setAll] = useState(false);
  const closed = options.closed.includes(`elenco-${row.key}`);
  // The late ones first, then by delivery; the closed ones (with "Mostra le fatte") at the bottom.
  const issues = sortBy(row.issues, [
    (issue) => issue.atlante_moment === "fatto",
    (issue) => !isLate(issue, today),
    (issue) => issue.target_date ?? "9999",
  ]);
  const shown = all ? issues : issues.slice(0, GROUP_ROWS);
  return (
    <>
      <button
        type="button"
        onClick={() => options.toggleClosed(`elenco-${row.key}`)}
        className="flex h-10 items-center gap-2 border-t border-subtle bg-layer-1 px-3.5 text-left"
        aria-expanded={!closed}
        data-atlante="sfera-group"
      >
        {closed ? (
          <ChevronRightOutline width={14} height={14} className="text-tertiary" />
        ) : (
          <ChevronDownOutline width={14} height={14} className="text-tertiary" />
        )}
        {row.header}
        <span className="text-caption-md-regular text-tertiary">
          {t("atlante.sfera.tasks", { count: row.issues.length })}
        </span>
        {row.late > 0 && (
          <span className="text-caption-md-regular text-danger-primary">
            · {t("atlante.sfera.late", { count: row.late })}
          </span>
        )}
      </button>
      {!closed &&
        shown.map((issue) =>
          compact ? (
            <button
              key={issue.id}
              type="button"
              onClick={() => onOpen(issue)}
              className="flex flex-col gap-1.5 border-t border-subtle px-3.5 py-2.5 text-left"
              data-atlante="sfera-row"
            >
              <span className="flex min-w-0 items-center gap-2">
                <span className="shrink-0 font-code text-caption-md-regular text-tertiary">{code(issue)}</span>
                <span className="truncate text-body-sm-medium text-primary">{issue.name}</span>
              </span>
              <span className="flex flex-wrap items-center gap-2">
                <Phase issue={issue} />
                <Person id={issue.assignee_ids?.[0]} />
                <DueChip due={issue.target_date ?? null} late={isLate(issue, today)} />
              </span>
            </button>
          ) : (
            <button
              key={issue.id}
              type="button"
              onClick={() => onOpen(issue)}
              className={cn(
                "grid h-11 items-center border-t border-subtle px-3.5 text-left hover:bg-layer-transparent-hover",
                GRID
              )}
              data-atlante="sfera-row"
            >
              <span className="font-code text-caption-md-regular text-tertiary">{code(issue)}</span>
              <span className="flex min-w-0 items-center gap-2 pr-3">
                <span className="truncate text-body-sm-medium text-primary">{issue.name}</span>
                {issue.priority === "urgent" && (
                  <span className="inline-flex h-5 shrink-0 items-center gap-1 rounded-sm bg-danger-subtle px-1.5 text-caption-sm-medium text-danger-primary">
                    <span className="size-1.5 rounded-full bg-danger-primary" />
                    {t("atlante.card.urgent")}
                  </span>
                )}
              </span>
              <span className="min-w-0">
                <Phase issue={issue} />
              </span>
              <Person id={issue.assignee_ids?.[0]} />
              <span>
                <DueChip due={issue.target_date ?? null} late={isLate(issue, today)} />
              </span>
              <Published day={issue.atlante_publish_date} />
            </button>
          )
        )}
      {!closed && issues.length > GROUP_ROWS && !all && (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="h-10 border-t border-subtle px-3.5 text-left text-body-sm-regular text-secondary hover:bg-layer-transparent-hover"
        >
          {t("atlante.your_work.more_done", { count: issues.length - GROUP_ROWS })}
        </button>
      )}
    </>
  );
});

/** The List of the Sfera (regole_sfera.py): grouped by client, person, kind of work, project or moment; Codice,
 * Titolo, Fase, Chi ci lavora, Consegna, Pubblicazione. No "ho finito" circle: that is only where the task is yours. */
export const AtlanteSferaList = observer(function AtlanteSferaList(props: {
  rows: TBoardRow[];
  options: TSferaOptions;
  today: string;
  onOpen: (issue: TAtlanteBoardIssue) => void;
  /** On the phone: code and title, then phase, person and delivery, one under the other. */
  compact?: boolean;
}) {
  const { rows, options, today, onOpen, compact = false } = props;
  const { t } = useTranslation();
  return (
    <div
      className="flex flex-col overflow-hidden rounded-[10px] border border-subtle bg-surface-1"
      data-atlante="sfera-list"
    >
      <div
        className={cn(
          "h-10 items-center px-3.5 text-caption-md-medium text-tertiary",
          compact ? "hidden" : "grid",
          GRID
        )}
        data-atlante="sfera-list-head"
      >
        <span>{t("atlante.your_work.columns.codice")}</span>
        <span>{t("atlante.your_work.columns.titolo")}</span>
        <span>{t("atlante.your_work.columns.fase")}</span>
        <span>{t("atlante.sfera.list.who")}</span>
        <span>{t("atlante.your_work.columns.consegna")}</span>
        <span>{t("atlante.your_work.columns.pubblicazione")}</span>
      </div>
      {rows.map((row) => (
        <Group key={row.key} row={row} options={options} today={today} onOpen={onOpen} compact={compact} />
      ))}
    </div>
  );
});
