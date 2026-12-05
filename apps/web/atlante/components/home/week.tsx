/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { CalendarLayoutOutline, DueDateOutline, OverdueOutline, StartDateOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ClientSquare } from "@/atlante/components/home/shared";
import type { TAtlanteHome, TAtlanteWeekCell } from "@/atlante/types";

type Props = {
  home: TAtlanteHome;
  chosenDay: string | null;
  choose: (day: string | null) => void;
  openCalendar: () => void;
  openNextWeek: () => void;
  compact: boolean;
};

const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

/** The number of the day: today in the full circle, as in Plane's calendar; the chosen day takes the full circle
 * and today keeps a light one. */
function DayNumber({ cell, chosenDay, size }: { cell: TAtlanteWeekCell; chosenDay: string | null; size: number }) {
  const chosen = chosenDay === cell.date;
  const full = chosen || (cell.today && !chosenDay);
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full font-semibold",
        full && "bg-accent-primary text-on-color",
        !full && cell.today && "bg-accent-subtle text-accent-primary",
        !full && !cell.today && (cell.past ? "text-tertiary" : "text-primary")
      )}
      style={{ minWidth: size, height: size, fontSize: size >= 28 ? 15 : 14, padding: "0 3px" }}
      data-atlante={cell.today ? "week-today" : undefined}
    >
      {cell.number}
    </span>
  );
}

function Line({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <span className={cn("flex h-5 min-w-0 items-center gap-1.5 text-caption-md-regular whitespace-nowrap", className)}>
      {children}
    </span>
  );
}

function CellBody({ cell, kind }: { cell: TAtlanteWeekCell; kind: TAtlanteHome["kind"] }) {
  const { t } = useTranslation();
  if (cell.holiday) return <Line className="text-placeholder">{t("atlante.home.holiday")}</Line>;
  if (kind === "esegue") {
    const tasks = cell.tasks ?? [];
    // The days gone show only what is still late from them.
    if (!tasks.length)
      return (
        <Line className="text-placeholder">
          {t(cell.past ? "atlante.home.nothing_late" : "atlante.home.no_delivery")}
        </Line>
      );
    return (
      <>
        {tasks.slice(0, 2).map((task) => (
          <Line key={task.id} className={task.late ? "text-danger-primary" : "text-secondary"}>
            <ClientSquare color={task.color} />
            <span className="truncate">{task.title}</span>
          </Line>
        ))}
        {tasks.length > 2 && (
          <Line className="text-tertiary">{t("atlante.home.more_tasks", { count: tasks.length - 2 })}</Line>
        )}
      </>
    );
  }
  const late = cell.late ?? 0;
  // The days gone show only what is still late from them.
  if (cell.past)
    return late ? (
      <Line className="text-danger-primary">
        <OverdueOutline width={13} height={13} />
        {t("atlante.home.late_count", { count: late })}
      </Line>
    ) : (
      <Line className="text-placeholder">{t("atlante.home.nothing_late")}</Line>
    );
  return (
    <>
      <Line className="text-secondary">
        <DueDateOutline width={13} height={13} className="text-tertiary" />
        {plural(cell.deliveries ?? 0, t("atlante.home.delivery"), t("atlante.home.deliveries"))}
      </Line>
      {cell.releases ? (
        <Line className="text-secondary">
          <StartDateOutline width={13} height={13} className="text-tertiary" />
          {plural(cell.releases, t("atlante.home.release"), t("atlante.home.releases"))}
        </Line>
      ) : (
        <Line className="text-placeholder">{t("atlante.home.no_release")}</Line>
      )}
      {late > 0 && (
        <Line className="text-danger-primary">
          <OverdueOutline width={13} height={13} />
          {t("atlante.home.late_count", { count: late })}
        </Line>
      )}
    </>
  );
}

/** The week (regole_home: "La settimana"): Monday to Friday and the next week. */
export const AtlanteWeek = observer(function AtlanteWeek(props: Props) {
  const { home, chosenDay, choose, openCalendar, openNextWeek, compact } = props;
  const { t } = useTranslation();
  const executes = home.kind === "esegue";
  const title = executes
    ? t("atlante.home.your_week")
    : home.kind === "segue"
      ? t("atlante.home.projects_week")
      : t("atlante.home.agency_week");
  const next = home.week.next;

  if (compact)
    // On the phone: five boxes, the number in a circle of 28 px, a dot for every delivery (red if late).
    return (
      <div className="grid grid-cols-5 gap-1.5" data-atlante="week">
        {home.week.days.map((cell) => {
          const lateFlags = executes
            ? (cell.tasks ?? []).map((task) => task.late)
            : Array.from({ length: Math.min(cell.deliveries ?? 0, 4) }, (_, place) => place < (cell.late ?? 0));
          // A dot for each delivery: they never move, their place is their name.
          const dots = lateFlags.slice(0, 4).map((late, place) => ({ late, name: `${cell.date}-${place}` }));
          return (
            <button
              key={cell.date}
              type="button"
              className={cn(
                "flex flex-col items-center gap-1 rounded-lg py-1.5",
                chosenDay === cell.date && "bg-layer-1"
              )}
              onClick={() => choose(chosenDay === cell.date ? null : cell.date)}
              data-atlante="week-day"
            >
              <span className="text-caption-sm-regular text-tertiary">{cell.short}</span>
              <DayNumber cell={cell} chosenDay={chosenDay} size={28} />
              <span className="flex h-1.5 items-center gap-0.5">
                {dots.map((dot) => (
                  <span
                    key={dot.name}
                    className={cn("size-1.5 rounded-full", dot.late ? "bg-danger-primary" : "bg-layer-3")}
                  />
                ))}
              </span>
            </button>
          );
        })}
      </div>
    );

  return (
    <section className="flex flex-col gap-2" data-atlante="week">
      <div className="flex items-center justify-between gap-2">
        <span className="text-body-sm-semibold text-secondary">{title}</span>
        <button
          type="button"
          className="inline-flex h-6 items-center gap-1.5 rounded-md px-2 text-caption-md-medium text-secondary hover:bg-layer-transparent-hover"
          onClick={openCalendar}
        >
          <CalendarLayoutOutline width={14} height={14} />
          {executes ? t("atlante.home.open_calendar") : t("atlante.home.releases_calendar")}
        </button>
      </div>
      <div
        className="grid grid-cols-[repeat(5,minmax(0,1fr))_168px] overflow-hidden rounded-[10px] border border-subtle bg-surface-1"
        data-atlante="week-grid"
      >
        {home.week.days.map((cell) => (
          <button
            key={cell.date}
            type="button"
            className={cn(
              "flex min-w-0 flex-col gap-1.5 border-l border-subtle px-3 pt-2.5 pb-3 text-left first:border-l-0",
              chosenDay === cell.date && "bg-layer-1"
            )}
            onClick={() => choose(chosenDay === cell.date ? null : cell.date)}
            data-atlante="week-day"
            data-date={cell.date}
          >
            <span className="flex h-[22px] items-center gap-1.5 text-caption-md-regular whitespace-nowrap text-tertiary">
              {cell.short}
              <DayNumber cell={cell} chosenDay={chosenDay} size={22} />
              {cell.today && (
                <span className="ml-auto text-caption-md-medium text-tertiary">{t("atlante.home.today")}</span>
              )}
            </span>
            <CellBody cell={cell} kind={home.kind} />
          </button>
        ))}
        <button
          type="button"
          className="flex min-w-0 flex-col gap-1.5 border-l border-subtle bg-layer-1 px-3 pt-2.5 pb-3 text-left"
          onClick={openNextWeek}
          data-atlante="week-next"
        >
          <span className="flex h-[22px] items-center text-caption-md-regular text-tertiary">
            {t("atlante.home.next_week")}
          </span>
          <Line className="text-secondary">
            <DueDateOutline width={13} height={13} className="text-tertiary" />
            {plural(next.deliveries, t("atlante.home.delivery"), t("atlante.home.deliveries"))}
          </Line>
          {executes ? (
            next.days_text ? (
              <Line className="text-tertiary">
                <span className="truncate">{next.days_text}</span>
              </Line>
            ) : null
          ) : (
            <Line className="text-secondary">
              <StartDateOutline width={13} height={13} className="text-tertiary" />
              {plural(next.releases ?? 0, t("atlante.home.release"), t("atlante.home.releases"))}
            </Line>
          )}
        </button>
      </div>
    </section>
  );
});
