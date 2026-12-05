/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useContext } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import type { KeyedMutator } from "swr";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { StoreContext } from "@/lib/store-context";
import { IssueService } from "@/services/issue/issue.service";
import { byDay } from "@/atlante/calendar";
import type { TCalendarOptions, TCalendarWhich } from "@/atlante/calendar-options";
import { atlantePhasesService } from "@/atlante/hooks/use-phases";
import { refreshAfterPhaseChange } from "@/atlante/store/phase-refresh";
import type { TAtlanteCalendar, TAtlanteCalendarEntry } from "@/atlante/types";
import { AtlanteCalendarGrid } from "./grid";
import { AtlanteCalendarPhone } from "./phone";
import { AtlanteCalendarToolbar } from "./toolbar";

const issueService = new IssueService();

type TError = { error?: string; detail?: string } | undefined;

/** Moving a task to another day and adding one: the date the person looks at changes, the other stays. Delivery
 * is Plane's due date; the publication date goes through Atlante, which recomputes a delivery counted from it. */
export function useCalendarActions(
  workspaceSlug: string,
  which: TCalendarWhich,
  data: TAtlanteCalendar | undefined,
  mutate: KeyedMutator<TAtlanteCalendar>
) {
  const { t } = useTranslation();
  const context = useContext(StoreContext);
  const failed = useCallback(
    (error: unknown) => {
      const reason = error as TError;
      setToast({
        type: "error",
        title: t("atlante.calendar.not_saved"),
        message: reason?.error ?? reason?.detail ?? "",
      });
    },
    [t]
  );

  const setDate = useCallback(
    async (projectId: string, issueId: string, day: string) => {
      if (which === "consegna") {
        await issueService.patchIssue(workspaceSlug, projectId, issueId, { target_date: day });
        context?.issue.issues.updateIssue(issueId, { target_date: day });
        return;
      }
      await atlantePhasesService.setTaskChoices(workspaceSlug, projectId, issueId, { pubblicazione: day });
      context?.issue.issues.updateIssue(issueId, { atlante_publish_date: day });
      if (context) await refreshAfterPhaseChange(context.issue, workspaceSlug, projectId, issueId);
    },
    [context, which, workspaceSlug]
  );

  const move = useCallback(
    (entryId: string, day: string) => {
      const entry = data?.entries.find((item) => item.id === entryId);
      if (!entry || entry.day === day) return;
      const moved = { ...entry, day, ...(which === "consegna" ? { due: day } : { published: day }) };
      void mutate(
        async (current) => {
          await setDate(entry.project_id, entry.id, day);
          return current;
        },
        {
          optimisticData: (current) =>
            current
              ? { ...current, entries: current.entries.map((item) => (item.id === entryId ? moved : item)) }
              : current!,
          rollbackOnError: true,
          revalidate: true,
        }
      ).catch(failed);
    },
    [data, failed, mutate, setDate, which]
  );

  /** A new task in a day: with that delivery (or publication), for `assignee` when given. */
  const create = useCallback(
    async (day: string, title: string, projectId: string, assignee?: string) => {
      try {
        const issue = await issueService.createIssue(workspaceSlug, projectId, {
          name: title,
          ...(which === "consegna" ? { target_date: day } : {}),
          ...(assignee ? { assignee_ids: [assignee] } : {}),
        });
        if (which === "pubblicazione")
          await atlantePhasesService.setTaskChoices(workspaceSlug, projectId, issue.id, { pubblicazione: day });
      } catch (error) {
        failed(error);
      }
      await mutate();
    },
    [failed, mutate, which, workspaceSlug]
  );

  return { move, create };
}

type Props = {
  workspaceSlug: string;
  options: TCalendarOptions;
  data: TAtlanteCalendar | undefined;
  /** The tasks after the filters of this calendar (kind of work, person). */
  entries: TAtlanteCalendarEntry[];
  filters?: ReactNode;
  canDrag: (entry: TAtlanteCalendarEntry) => boolean;
  onMove: (entryId: string, day: string) => void;
  quickAdd?: (day: string, always: boolean) => ReactNode;
};

/** One calendar for Il tuo lavoro, the project and (pezzo 4) the Sfera: the bar, the month or the week, and on
 * the phone the month with the dots and the tasks of a day. */
export const AtlanteCalendar = observer(function AtlanteCalendar(props: Props) {
  const { workspaceSlug, options, data, entries, filters, canDrag, onMove, quickAdd } = props;
  const { setPeekIssue } = useIssueDetail();
  const today = data?.today ?? options.anchor;
  const days = byDay(entries);
  const open = (entry: TAtlanteCalendarEntry) =>
    setPeekIssue({ workspaceSlug, projectId: entry.project_id, issueId: entry.id });

  return (
    <div className="h-full w-full overflow-auto" data-atlante="calendar">
      <div className="hidden px-6 pt-4 pb-10 md:block">
        <AtlanteCalendarToolbar options={options} today={today} filters={filters} />
        <AtlanteCalendarGrid
          options={options}
          days={days}
          today={today}
          canDrag={canDrag}
          onOpen={open}
          onMove={onMove}
          quickAdd={quickAdd ? (day) => quickAdd(day, false) : undefined}
        />
      </div>
      <div className="md:hidden">
        <AtlanteCalendarPhone
          options={options}
          days={days}
          today={today}
          onOpen={open}
          quickAdd={quickAdd ? (day) => quickAdd(day, true) : undefined}
        />
      </div>
    </div>
  );
});
