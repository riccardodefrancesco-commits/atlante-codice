/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useHome } from "@/hooks/store/use-home";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useUser } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import useSize from "@/hooks/use-window-size";
import { ProjectService } from "@/services/project/project.service";
import { WorkspaceNotificationService } from "@/services/workspace-notification.service";
import {
  AtlanteApprovalsPanel,
  AtlanteAsksPanel,
  AtlanteFreePanel,
  AtlanteProjectsPanel,
  AtlanteProjectsStatePanel,
  AtlanteToAssignPanel,
  AtlanteProjectsWithoutAccountPanel,
} from "@/atlante/components/home/panels";
import { Sentence } from "@/atlante/components/home/shared";
import { AtlanteTodoList } from "@/atlante/components/home/todo-list";
import { usePendingPasses } from "@/atlante/components/home/use-pending-passes";
import { AtlanteWeek } from "@/atlante/components/home/week";
import { addDays, isoDay, shownMonday, toDay } from "@/atlante/calendar";
import type { TCalendarLayout } from "@/atlante/calendar";
import { sferaCalendar, yourWorkCalendar } from "@/atlante/calendar-options";
import { sferaOptions } from "@/atlante/sfera-options";
import { yourWorkOptions } from "@/atlante/your-work-options";
import type { THomeGrouping, THomeWhose } from "@/atlante/home";
import { atlanteHomeService } from "@/atlante/services/home.service";
import type { TAtlanteHomeAsk, TAtlanteHomePanel, TAtlanteWorkRow } from "@/atlante/types";

const projectService = new ProjectService();
const notificationService = new WorkspaceNotificationService();

export const homeKey = (workspaceSlug: string) => `ATLANTE_HOME_${workspaceSlug}`;
// The panels' column: 340 px for who executes, 400 for who follows the clients, 390 for who coordinates.
const PANELS_WIDTH = { esegue: "xl:w-[340px]", segue: "xl:w-[400px]", coordina: "xl:w-[390px]" };

/** What a person chose in the list, remembered on this device (regole_home: "La scelta si ricorda"). */
function useRemembered<T extends string>(key: string, fallback: T): [T, (value: T) => void] {
  const [value, setValue] = useState<T>(fallback);
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(key);
      setValue((saved as T | null) ?? fallback);
    } catch {
      setValue(fallback);
    }
  }, [key, fallback]);
  const remember = (next: T) => {
    setValue(next);
    try {
      window.localStorage.setItem(key, next);
    } catch {
      // only for this visit
    }
  };
  return [value, remember];
}

/** The Home by role (screen 2, compito 03, pezzo 2): greeting and sentence, the week, "Da fare" on the left and
 * the panels on the right; under 1280 px the panels go under the list, on the phone everything in one column. */
export const AtlanteHome = observer(function AtlanteHome({ workspaceSlug }: { workspaceSlug: string }) {
  const { t } = useTranslation();
  const router = useAppRouter();
  const { data: currentUser } = useUser();
  const { widgetsMap } = useHome();
  const { setPeekIssue } = useIssueDetail();
  const [width] = useSize();
  const compact = width < 768;
  const { data: home, mutate } = useSWR(workspaceSlug ? homeKey(workspaceSlug) : null, () =>
    atlanteHomeService.getHome(workspaceSlug)
  );
  const refresh = useCallback(() => void mutate(), [mutate]);
  const { pending, start } = usePendingPasses(workspaceSlug, refresh);
  const [chosenDay, setChosenDay] = useState<string | null>(null);
  const userKey = currentUser?.id ?? "persona";
  const coordinates = home?.kind === "coordina";
  const [grouping, setGrouping] = useRemembered<THomeGrouping>(
    `atlante-home-grouping-${userKey}`,
    coordinates ? "persona" : "giorno"
  );
  const [whose, setWhose] = useRemembered<THomeWhose>(`atlante-home-whose-${userKey}`, coordinates ? "team" : "mine");

  if (!home) return null;
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
  const shown = (panel: TAtlanteHomePanel) =>
    home.panels.includes(panel) && widgetsMap[`atlante_${panel}`]?.is_enabled !== false;
  const chosenCell = home.week.days.find((cell) => cell.date === chosenDay);
  const yourWork = () => router.push(`/${workspaceSlug}/profile/${currentUser?.id}/assigned/`);
  // Il tuo lavoro, view Calendar (pezzo 3): who executes on the deliveries, who follows the clients on the
  // publications; who coordinates goes to the Calendar of the Sfera (pezzo 4).
  // `day` null: the day "Oggi" opens (on Saturday and Sunday the Monday after, #101), not the bare today.
  const calendarOf = (layout: TCalendarLayout, day: string | null) => {
    if (!currentUser?.id) return;
    // Who coordinates: the Calendar of the Sfera di cristallo (pezzo 4), on the releases.
    if (home.kind === "coordina") {
      sferaOptions.load(currentUser.id);
      // "Tutto il lavoro" in the calendar, never a saved view (#104).
      sferaOptions.openAllWork("calendario");
      sferaCalendar.load(currentUser.id);
      sferaCalendar.setWhich("pubblicazione");
      sferaCalendar.setLayout(layout);
      if (day) sferaCalendar.goTo(day);
      else sferaCalendar.goToToday(home.today);
      router.push(`/${workspaceSlug}/sfera/`);
      return;
    }
    yourWorkOptions.load(currentUser.id);
    yourWorkOptions.setCalendar(true);
    yourWorkCalendar.load(currentUser.id);
    yourWorkCalendar.setWhich(home.kind === "esegue" ? "consegna" : "pubblicazione");
    yourWorkCalendar.setLayout(layout);
    if (day) yourWorkCalendar.goTo(day);
    else yourWorkCalendar.goToToday(home.today);
    yourWork();
  };
  // The week after the one the Home shows: on Sunday 1 November, 9-13 November.
  const nextMonday = isoDay(addDays(shownMonday(toDay(home.today)), 7));

  const open = (projectId: string, issueId: string) => setPeekIssue({ workspaceSlug, projectId, issueId });
  const openRow = (row: TAtlanteWorkRow) => {
    open(row.project_id, row.id);
    // Who has to look at a work: the sheet on the section Revisioni.
    if (row.part === "guardare")
      window.setTimeout(
        () => document.querySelector('[data-atlante="reviews"]')?.scrollIntoView({ block: "start" }),
        600
      );
  };
  const openAsk = (ask: TAtlanteHomeAsk) => {
    void notificationService.markNotificationAsRead(workspaceSlug, ask.id).then(refresh);
    if (ask.project_id && ask.issue_id) open(ask.project_id, ask.issue_id);
  };
  const openProject = (projectId: string) => router.push(`/${workspaceSlug}/projects/${projectId}/issues/`);
  // "I tuoi progetti": the board with the filter executor = me ("Solo le mie"), as if the person chose it.
  const openMine = async (projectId: string) => {
    try {
      await projectService.updateProjectUserProperties(workspaceSlug, projectId, {
        rich_filters: { assignee_id__in: currentUser?.id ?? "" },
      });
    } finally {
      openProject(projectId);
    }
  };

  return (
    <div
      className="mx-auto flex w-full max-w-[1120px] flex-col gap-[18px] pt-[22px] pb-10"
      data-atlante="home"
      data-kind={home.kind}
    >
      <div className="flex flex-col gap-1.5">
        <div className="flex flex-wrap items-baseline gap-3">
          <h1 className={cn("font-semibold tracking-[-0.01em] text-primary", compact ? "text-[18px]" : "text-[22px]")}>
            {t(`atlante.greeting.${greeting}`)}, {home.name}
          </h1>
          <span className="text-body-xs-regular text-tertiary">{home.date_text}</span>
        </div>
        <Sentence
          pieces={home.sentence}
          className={cn("leading-[1.45] text-secondary", compact ? "text-[14px]" : "text-[15px]")}
        />
      </div>

      <AtlanteWeek
        home={home}
        chosenDay={chosenDay}
        choose={setChosenDay}
        openCalendar={() => calendarOf("mese", null)}
        openNextWeek={() => calendarOf("settimana", nextMonday)}
        compact={compact}
      />

      <div className="flex flex-col gap-5 xl:flex-row xl:items-start">
        <AtlanteTodoList
          home={home}
          whose={whose}
          setWhose={setWhose}
          grouping={grouping}
          setGrouping={setGrouping}
          chosenDay={chosenDay}
          chosenLabel={chosenCell ? `${chosenCell.short} ${chosenCell.number}` : ""}
          clearDay={() => setChosenDay(null)}
          pending={pending}
          compact={compact}
          onOpen={openRow}
          onPass={start}
        />
        <aside
          className={cn("flex w-full shrink-0 flex-col gap-3", PANELS_WIDTH[home.kind])}
          data-atlante="home-panels"
        >
          {shown("ti_chiedono") && home.ti_chiedono && (
            <AtlanteAsksPanel
              panel={home.ti_chiedono}
              onOpen={openAsk}
              openAll={() => router.push(`/${workspaceSlug}/notifications/`)}
            />
          )}
          {shown("tuoi_progetti") && home.tuoi_progetti && (
            <AtlanteProjectsPanel projects={home.tuoi_progetti} openProject={(id) => void openMine(id)} />
          )}
          {shown("da_assegnare") && home.da_assegnare && (
            <AtlanteToAssignPanel
              workspaceSlug={workspaceSlug}
              rows={home.da_assegnare}
              onOpen={open}
              onAssigned={refresh}
            />
          )}
          {home.progetti_senza_account && (
            <AtlanteProjectsWithoutAccountPanel workspaceSlug={workspaceSlug} panel={home.progetti_senza_account} />
          )}
          {shown("approvazioni") && home.approvazioni && (
            <AtlanteApprovalsPanel rows={home.approvazioni} onOpen={open} />
          )}
          {shown("stato_progetti") && home.stato_progetti && (
            <AtlanteProjectsStatePanel rows={home.stato_progetti} openProject={openProject} />
          )}
          {shown("chi_libero") && home.chi_libero && (
            <AtlanteFreePanel
              panel={home.chi_libero}
              onOpen={open}
              openTeam={() => {
                // "Tutto il team": the Sfera di cristallo with the rows by person (pezzo 4).
                if (currentUser?.id) sferaOptions.load(currentUser.id);
                // "Tutto il lavoro" by person, never a saved view (#104).
                sferaOptions.openAllWork("bacheca", "persona");
                router.push(`/${workspaceSlug}/sfera/`);
              }}
            />
          )}
        </aside>
      </div>
    </div>
  );
});
