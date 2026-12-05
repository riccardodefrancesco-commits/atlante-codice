/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect } from "react";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import useSWR from "swr";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { EIssuesStoreType } from "@plane/types";
import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useUser, useUserPermissions } from "@/hooks/store/user";
import { calendarRange } from "@/atlante/calendar";
import { projectCalendar, sferaCalendar, yourWorkCalendar } from "@/atlante/calendar-options";
import type { TCalendarOptions } from "@/atlante/calendar-options";
import { usePlaneFilters } from "@/atlante/hooks/use-plane-filters";
import { atlanteHomeService } from "@/atlante/services/home.service";
import type { TAtlanteCalendarEntry } from "@/atlante/types";
import { AtlanteQuickFilters } from "@/atlante/components/sfera/filters";
import { applyQuickFilters } from "@/atlante/sfera";
import type { TSferaOptions } from "@/atlante/sfera-options";
import { AtlanteCalendar, useCalendarActions } from "./calendar";
import { AtlanteCalendarDisplayOptions } from "./display-options";
import { AtlanteCalendarQuickAdd } from "./quick-add";
import { CalendarChoice, ComingToggle } from "./toolbar";
import { personName } from "@/atlante/person-name";

/** "Tipo di lavoro": the kinds of the tasks on screen. */
const WorkTypeChoice = observer(function WorkTypeChoice(props: {
  options: TCalendarOptions;
  entries: TAtlanteCalendarEntry[];
}) {
  const { options, entries } = props;
  const { t } = useTranslation();
  const kinds = new Map<string, string>();
  for (const entry of entries) if (entry.work_type) kinds.set(entry.work_type, entry.work_type_name);
  if (options.workType && !kinds.has(options.workType)) kinds.set(options.workType, options.workType);
  const chosen = options.workType ? kinds.get(options.workType) : t("atlante.calendar.all");
  return (
    <CalendarChoice
      name="calendar-work-type"
      label={`${t("atlante.calendar.work_type")}: ${chosen?.toLowerCase()}`}
      value={options.workType ?? ""}
      items={[
        { value: "", label: t("atlante.calendar.all_work_types") },
        ...Array.from(kinds, ([value, label]) => ({ value, label })),
      ]}
      onChange={(value) => options.setWorkType(value || null)}
    />
  );
});

const ofWorkType = (options: TCalendarOptions) => (entry: TAtlanteCalendarEntry) =>
  !options.workType || entry.work_type === options.workType;

/** Il tuo lavoro, view Calendar (screen 3, gen10.py): the tasks of the person on the day of their delivery or
 * publication, the ones on the way and the done ones. Only the person moves them and adds new ones. */
export const AtlanteYourWorkCalendar = observer(function AtlanteYourWorkCalendar(props: {
  workspaceSlug: string;
  userId: string;
}) {
  const { workspaceSlug, userId } = props;
  const options = yourWorkCalendar;
  const { joinedProjectIds } = useProject();
  useEffect(() => options.load(userId), [options, userId]);
  const filters = usePlaneFilters(EIssuesStoreType.PROFILE);
  const range = calendarRange(options.layout, new Date(`${options.anchor}T12:00:00`));
  const { data, mutate } = useSWR(
    ["ATLANTE_YOUR_WORK_CALENDAR", workspaceSlug, userId, ...range, options.which, filters],
    () => atlanteHomeService.getYourWorkCalendar(workspaceSlug, userId, range, options.which, filters),
    { keepPreviousData: true }
  );
  const { move, create } = useCalendarActions(workspaceSlug, options.which, data, mutate);
  const editable = !!data?.editable;
  const entries = (data?.entries ?? []).filter(ofWorkType(options));

  return (
    <AtlanteCalendar
      workspaceSlug={workspaceSlug}
      options={options}
      data={data}
      entries={entries}
      filters={
        <>
          <WorkTypeChoice options={options} entries={data?.entries ?? []} />
          <ComingToggle options={options} />
        </>
      }
      canDrag={(entry) => editable && (entry.state === "" || entry.state === "rit")}
      onMove={move}
      quickAdd={
        editable
          ? (day, always) => (
              <AtlanteCalendarQuickAdd
                projectIds={joinedProjectIds}
                firstProject={options.lastProject}
                always={always}
                onCreate={async (title, projectId) => {
                  options.setLastProject(projectId);
                  await create(day, title, projectId, userId);
                }}
              />
            )
          : undefined
      }
    />
  );
});

/** "Persona" of the calendar of the project: who works on the tasks on screen. */
const PersonChoice = observer(function PersonChoice(props: {
  options: TCalendarOptions;
  entries: TAtlanteCalendarEntry[];
}) {
  const { options, entries } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const ids = Array.from(new Set(entries.flatMap((entry) => entry.executor_ids)));
  const name = (id: string) => personName(getUserDetails(id));
  const people = sortBy(
    ids.map((id) => ({ value: id, label: name(id) })),
    (person) => person.label.toLowerCase()
  );
  return (
    <CalendarChoice
      name="calendar-person"
      label={`${t("atlante.calendar.person")}: ${options.executor ? name(options.executor) : t("atlante.calendar.everybody")}`}
      value={options.executor ?? ""}
      items={[{ value: "", label: t("atlante.calendar.everybody_long") }, ...people]}
      onChange={(value) => options.setExecutor(value || null)}
    />
  );
});

/** The calendar of the project (screen 6, gen11.py): all its tasks, Pubblicazione at the start, the photo of who
 * works on each. Who works in the project moves them and adds new ones. */
export const AtlanteProjectCalendar = observer(function AtlanteProjectCalendar(props: {
  workspaceSlug: string;
  projectId: string;
}) {
  const { workspaceSlug, projectId } = props;
  const options = projectCalendar;
  const { data: currentUser } = useUser();
  const { allowPermissions } = useUserPermissions();
  useEffect(() => {
    if (currentUser?.id) options.load(currentUser.id);
  }, [options, currentUser?.id]);
  useEffect(() => options.setExecutor(null), [options, projectId]);
  const filters = usePlaneFilters(EIssuesStoreType.PROJECT);
  const range = calendarRange(options.layout, new Date(`${options.anchor}T12:00:00`));
  const { data, mutate } = useSWR(
    ["ATLANTE_PROJECT_CALENDAR", workspaceSlug, projectId, ...range, options.which, filters],
    () => atlanteHomeService.getProjectCalendar(workspaceSlug, projectId, range, options.which, filters),
    { keepPreviousData: true }
  );
  const { move, create } = useCalendarActions(workspaceSlug, options.which, data, mutate);
  const editable = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.PROJECT,
    workspaceSlug,
    projectId
  );
  const all = data?.entries ?? [];
  const entries = all
    .filter(ofWorkType(options))
    .filter((entry) => !options.executor || entry.executor_ids.includes(options.executor));

  return (
    <AtlanteCalendar
      workspaceSlug={workspaceSlug}
      options={options}
      data={data}
      entries={entries}
      filters={
        <>
          <WorkTypeChoice options={options} entries={all} />
          <PersonChoice options={options} entries={all} />
        </>
      }
      canDrag={(entry) => editable && entry.state !== "fatta"}
      onMove={move}
      quickAdd={
        editable
          ? (day, always) => (
              <AtlanteCalendarQuickAdd
                projectIds={[projectId]}
                firstProject={projectId}
                always={always}
                onCreate={(title) => create(day, title, projectId)}
              />
            )
          : undefined
      }
    />
  );
});

/** "Visualizza" of Il tuo lavoro in the view Calendar. */
export const AtlanteYourWorkCalendarDisplay = observer(function AtlanteYourWorkCalendarDisplay() {
  const { t } = useTranslation();
  return (
    <AtlanteCalendarDisplayOptions
      options={yourWorkCalendar}
      items={["cliente", "fase", "urgente", "codice", "progetto"]}
      doneHint={t("atlante.calendar.display.done_your_work")}
    />
  );
});

/** "Visualizza" of the project in the view Calendar. */
export const AtlanteProjectCalendarDisplay = observer(function AtlanteProjectCalendarDisplay() {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  useEffect(() => {
    if (currentUser?.id) projectCalendar.load(currentUser.id);
  }, [currentUser?.id]);
  return (
    <AtlanteCalendarDisplayOptions
      options={projectCalendar}
      items={["persona", "fase", "urgente", "codice"]}
      doneHint={t("atlante.calendar.display.done_project")}
    />
  );
});

/** A task of a calendar as the quick filters of the Sfera read it. */
const filterable = (entry: TAtlanteCalendarEntry) => ({
  ...entry,
  assignee_ids: entry.executor_ids,
  atlante_client_id: entry.client?.id ?? null,
  atlante_work_type: entry.work_type,
  target_date: entry.due,
  atlante_moment: entry.state === "fatta" ? ("fatto" as const) : ("in_lavorazione" as const),
});

/** The Calendar of the Sfera di cristallo (screen 8): the calendar of the releases, everybody's tasks, Pubblicazione
 * at the start; the filters Persona, Clienti (with the releases of the month) and Tipo di lavoro of the Sfera. */
export const AtlanteSferaCalendar = observer(function AtlanteSferaCalendar(props: {
  workspaceSlug: string;
  /** Plane's "Filtri" of the Sfera, as its lists send them. */
  planeFilters?: string;
  filters: TSferaOptions;
  followed: string[];
  onlyFollowed: boolean;
}) {
  const { workspaceSlug, planeFilters, filters, followed, onlyFollowed } = props;
  const { t } = useTranslation();
  const options = sferaCalendar;
  const { data: currentUser } = useUser();
  useEffect(() => {
    if (currentUser?.id) options.load(currentUser.id);
  }, [options, currentUser?.id]);
  const range = calendarRange(options.layout, new Date(`${options.anchor}T12:00:00`));
  const { data, mutate } = useSWR(
    ["ATLANTE_SFERA_CALENDAR", workspaceSlug, ...range, options.which, planeFilters],
    () => atlanteHomeService.getSferaCalendar(workspaceSlug, range, options.which, planeFilters),
    { keepPreviousData: true }
  );
  const { move } = useCalendarActions(workspaceSlug, options.which, data, mutate);
  const all = (data?.entries ?? []).map(filterable);
  const kept = new Set(
    applyQuickFilters(all, filters, {
      today: data?.today ?? options.anchor,
      followed,
      onlyFollowed,
      delivery: false,
    }).map((entry) => entry.id)
  );
  const entries = (data?.entries ?? []).filter((entry) => kept.has(entry.id));
  // Next to the clients, the releases (or deliveries) of the month on screen: not the days of the grid outside it.
  const month = options.anchor.slice(0, 7);
  const inPeriod = new Set(
    all.filter((entry) =>
      options.layout === "mese" ? entry.day.startsWith(month) : entry.day >= range[0] && entry.day <= range[1]
    )
  );

  return (
    <AtlanteCalendar
      workspaceSlug={workspaceSlug}
      options={options}
      data={data}
      entries={entries}
      filters={
        <AtlanteQuickFilters
          options={filters}
          issues={all}
          delivery={false}
          onlyFollowed={onlyFollowed}
          noneFollowed={onlyFollowed && !followed.length}
          counted={(issue) => inPeriod.has(issue as (typeof all)[number])}
          countLabel={(count) =>
            options.which === "consegna"
              ? t("atlante.sfera.deliveries", { count })
              : t("atlante.sfera.releases", { count })
          }
        />
      }
      canDrag={(entry) => entry.state !== "fatta"}
      onMove={move}
    />
  );
});
