/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { useMember } from "@/hooks/store/use-member";
import { AtlanteWorkRow } from "@/atlante/components/home/work-row";
import type { TPendingPass } from "@/atlante/components/home/use-pending-passes";
import type { THomeGroup, THomeGrouping, THomeWhose } from "@/atlante/home";
import { groupByClient, groupByDay, groupByPerson, groupByType, onDay } from "@/atlante/home";
import type { TAtlanteHome, TAtlanteWorkRow } from "@/atlante/types";

// Who coordinates sees the first four people, then one row that opens the others (regole_home).
const PEOPLE_SHOWN = 4;

type Props = {
  home: TAtlanteHome;
  whose: THomeWhose;
  setWhose: (whose: THomeWhose) => void;
  grouping: THomeGrouping;
  setGrouping: (grouping: THomeGrouping) => void;
  chosenDay: string | null;
  chosenLabel: string;
  clearDay: () => void;
  pending: Record<string, TPendingPass>;
  compact: boolean;
  onOpen: (row: TAtlanteWorkRow) => void;
  onPass: (row: TAtlanteWorkRow) => void;
};

function GroupHeader({ group, countText }: { group: THomeGroup; countText?: string }) {
  return (
    <div
      className={cn(
        "flex h-8 items-center gap-2 border-t border-subtle bg-layer-1 px-3.5 text-caption-md-semibold first:border-t-0",
        group.red ? "text-danger-primary" : "text-secondary"
      )}
      data-atlante="todo-group"
      data-group={group.key}
    >
      {group.personId && <ButtonAvatars showTooltip={false} userIds={group.personId} size="sm" />}
      <span className="truncate">{group.label}</span>
      <span className="font-normal text-tertiary">{countText ?? group.count}</span>
    </div>
  );
}

/** "Da fare" (regole_home): the person's tasks by day, client, kind of work or person; "Del team" for who follows
 * the clients and who coordinates. */
export const AtlanteTodoList = observer(function AtlanteTodoList(props: Props) {
  const { home, whose, setWhose, grouping, setGrouping, chosenDay, chosenLabel, clearDay, pending } = props;
  const { compact, onOpen, onPass } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const [allPeople, setAllPeople] = useState(false);
  const team = whose === "team";
  const coordinates = home.kind === "coordina";
  const rows = onDay(team ? home.team : home.mine, chosenDay);
  const counts = team ? home.team_counts : home.mine_counts;
  const nameOf = (id: string) =>
    getUserDetails(id)?.first_name || getUserDetails(id)?.display_name || t("atlante.home.nobody");

  // "Per persona" only in "Del team": in "Le mie" it would be one group with one's own name (prova di Rick).
  const shownGrouping: THomeGrouping = grouping === "persona" && !team ? "giorno" : grouping;
  let groups: THomeGroup[];
  if (shownGrouping === "cliente") groups = groupByClient(rows, t("atlante.home.without_client"));
  else if (shownGrouping === "tipo") groups = groupByType(rows, t("atlante.home.without_type"));
  else if (shownGrouping === "persona") groups = groupByPerson(rows, nameOf, home.buckets, coordinates && team);
  else groups = groupByDay(rows, home.buckets, chosenDay ? {} : counts);
  const people = groups.filter((group) => group.personId !== undefined);
  const hidden = coordinates && team && shownGrouping === "persona" && !allPeople ? people.slice(PEOPLE_SHOWN) : [];
  const shown = groups.filter((group) => !hidden.includes(group));
  const done = Object.values(pending).map((item) => item.row);
  const doneToday = whose === "mine" ? [...done, ...home.done_today.filter((row) => !pending[row.id])] : [];
  const visibleRows = shown.flatMap((group) => group.rows.filter((row) => !pending[row.id]));
  const title = coordinates && team ? t("atlante.home.today_in_agency") : t("atlante.home.todo");
  // All the tasks of the list, also the ones the groups do not show (prova di Rick: "Da fare 69" with 130 late).
  const counted = (bucket?: string) =>
    Object.entries(counts ?? {})
      .filter(([key]) => !bucket || key === bucket)
      .reduce((sum, [, count]) => sum + (count ?? 0), 0);
  const passing = (whose === "mine" ? home.mine : home.team).filter((row) => pending[row.id]).length;
  const total = coordinates && team ? counted("oggi") : counted() - passing;

  const groupings: { key: THomeGrouping; label: string; short: string }[] = [
    { key: "giorno", label: t("atlante.home.by_day"), short: t("atlante.home.by_day_short") },
    { key: "cliente", label: t("atlante.home.by_client"), short: t("atlante.home.by_client_short") },
    { key: "tipo", label: t("atlante.home.by_type"), short: t("atlante.home.by_type_short") },
    ...(home.kind === "esegue" || !team
      ? []
      : [{ key: "persona" as const, label: t("atlante.home.by_person"), short: t("atlante.home.by_person_short") }]),
  ];

  return (
    <section className="flex min-w-0 flex-1 flex-col gap-3" data-atlante="todo">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="flex items-center gap-2 text-h6-semibold text-primary">
          {title}
          <span className="text-body-sm-regular text-tertiary">{total}</span>
        </span>
        <span className="flex flex-nowrap items-center gap-2">
          {home.kind !== "esegue" && (
            <Tabs variant="contained" value={whose} onValueChange={(value) => setWhose(value as THomeWhose)}>
              <TabsList>
                <Tab value="mine" label={t("atlante.home.mine")} />
                <Tab value="team" label={t("atlante.home.team")} />
              </TabsList>
            </Tabs>
          )}
          <Tabs
            variant="contained"
            value={shownGrouping}
            onValueChange={(value) => setGrouping(value as THomeGrouping)}
          >
            <TabsList>
              {groupings.map((item) => (
                <Tab key={item.key} value={item.key} label={compact ? item.short : item.label} />
              ))}
            </TabsList>
          </Tabs>
        </span>
      </div>
      {chosenDay && (
        <span className="flex">
          <span
            className="inline-flex h-6 items-center gap-1.5 rounded-md border border-subtle bg-layer-1 pr-1.5 pl-2 text-caption-md-regular text-secondary"
            data-atlante="todo-day-filter"
          >
            {t("atlante.home.only_day", { day: chosenLabel })}
            <button
              type="button"
              className="flex size-4 items-center justify-center rounded-sm hover:bg-layer-transparent-hover"
              aria-label={t("atlante.home.clear_day")}
              onClick={clearDay}
            >
              <CloseOutline width={12} height={12} />
            </button>
          </span>
        </span>
      )}
      <div
        className="flex flex-col overflow-hidden rounded-[10px] border border-subtle bg-surface-1"
        data-atlante="todo-list"
      >
        {shown.map((group) => {
          const groupRows = group.rows.filter((row) => !pending[row.id]);
          if (!groupRows.length) return null;
          return (
            <div key={group.key} className="flex flex-col divide-y divide-subtle">
              <GroupHeader
                group={{
                  ...group,
                  count: Math.max(group.count - (group.rows.length - groupRows.length), groupRows.length),
                }}
                // "<nome> N oggi": who coordinates sees the deliveries of today of each person.
                countText={
                  group.personId !== undefined && coordinates && team
                    ? t("atlante.home.today_count", { count: groupRows.length })
                    : undefined
                }
              />
              {groupRows.map((row) => (
                <AtlanteWorkRow key={row.id} row={row} team={team} onOpen={onOpen} onPass={onPass} />
              ))}
              {group.count > group.rows.length && (
                <div className="flex h-9 items-center px-3.5 text-caption-md-regular text-tertiary">
                  {t("atlante.home.more_in_your_work", { count: group.count - group.rows.length })}
                </div>
              )}
            </div>
          );
        })}
        {hidden.length > 0 && (
          <button
            type="button"
            className="flex h-9 items-center border-t border-subtle px-3.5 text-left text-caption-md-regular text-tertiary hover:bg-layer-transparent-hover"
            onClick={() => setAllPeople(true)}
          >
            {t("atlante.home.other_people", {
              people: hidden.length,
              tasks: hidden.reduce((sum, group) => sum + group.rows.length, 0),
            })}
          </button>
        )}
        {doneToday.length > 0 && !chosenDay && (
          <div className="flex flex-col divide-y divide-subtle">
            <GroupHeader
              group={{ key: "fatte", label: home.buckets.fatte, rows: doneToday, count: doneToday.length }}
            />
            {doneToday.map((row) => (
              <AtlanteWorkRow key={row.id} row={row} pending={pending[row.id]} onOpen={onOpen} onPass={onPass} />
            ))}
          </div>
        )}
        {visibleRows.length === 0 && doneToday.length === 0 && (
          <div className="flex h-14 items-center px-3.5 text-body-sm-regular text-placeholder">
            {chosenDay ? t("atlante.home.nothing_that_day") : t("atlante.home.nothing_to_do")}
          </div>
        )}
      </div>
    </section>
  );
});
