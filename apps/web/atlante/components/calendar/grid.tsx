/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { dropTargetForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { calendarWeeks, dayNumber, isoDay, isWeekend, monthBlocks, shortDayName } from "@/atlante/calendar";
import type { TCalendarOptions } from "@/atlante/calendar-options";
import type { TAtlanteCalendarEntry } from "@/atlante/types";
import { AtlanteCalendarBlock } from "./block";

type Props = {
  options: TCalendarOptions;
  days: Map<string, TAtlanteCalendarEntry[]>;
  today: string;
  canDrag: (entry: TAtlanteCalendarEntry) => boolean;
  onOpen: (entry: TAtlanteCalendarEntry) => void;
  onMove: (entryId: string, day: string) => void;
  /** "Nuova task" at the bottom of a day, when the person can add one there. */
  quickAdd?: (day: string) => ReactNode;
};

function TodayNumber({ day, today, big = false }: { day: Date; today: string; big?: boolean }) {
  const isToday = isoDay(day) === today;
  if (!isToday) return <span>{dayNumber(day)}</span>;
  return (
    <span
      className={cn(
        "flex items-center justify-center rounded-full bg-accent-primary font-medium text-on-color",
        big ? "size-[22px] text-12" : "size-5 text-11"
      )}
      data-atlante="calendar-today"
    >
      {day.getDate()}
    </span>
  );
}

/** A day: the place where a task is dropped to move the date the person looks at. */
const Day = observer(function Day(props: Props & { day: Date; month: boolean; inMonth: boolean }) {
  const { day, month, inMonth, days, today, options, canDrag, onOpen, onMove, quickAdd } = props;
  const { t } = useTranslation();
  const ref = useRef<HTMLDivElement | null>(null);
  const [over, setOver] = useState(false);
  const key = isoDay(day);
  const entries = (days.get(key) ?? []).filter(
    (entry) => (options.showDone || entry.state !== "fatta") && (options.showComing || entry.state !== "arrivo")
  );
  const { shown, more } = month ? monthBlocks(entries) : { shown: entries, more: 0 };

  useEffect(() => {
    const element = ref.current;
    if (!element) return undefined;
    return dropTargetForElements({
      element,
      canDrop: ({ source }) => source.data.atlanteCalendar === true,
      onDragEnter: () => setOver(true),
      onDragLeave: () => setOver(false),
      onDrop: ({ source }) => {
        setOver(false);
        onMove(source.data.id as string, key);
      },
    });
  }, [key, onMove]);

  return (
    <div
      ref={ref}
      className={cn("group/day flex min-w-0 flex-col gap-[3px] px-1 pb-1.5", {
        "bg-layer-1": isWeekend(day),
        "bg-layer-transparent-hover": over,
        "min-h-[118px]": month,
        "min-h-[600px] gap-1 pt-2": !month,
      })}
      data-atlante="calendar-day"
      data-day={key}
    >
      {month && (
        <span
          className={cn("flex h-7 shrink-0 items-center justify-end px-1 text-11", {
            "font-medium text-primary": inMonth,
            "text-tertiary": !inMonth,
          })}
        >
          <TodayNumber day={day} today={today} />
        </span>
      )}
      {shown.map((entry) => (
        <AtlanteCalendarBlock
          key={entry.id}
          entry={entry}
          shown={options.shown}
          draggable={canDrag(entry)}
          onOpen={onOpen}
        />
      ))}
      {more > 0 && (
        <button
          type="button"
          className="w-fit px-1.5 py-0.5 text-left text-caption-sm-regular text-tertiary hover:text-secondary"
          onClick={() => {
            options.goTo(key);
            options.setLayout("settimana");
          }}
          data-atlante="calendar-more"
        >
          {more === 1 ? t("atlante.calendar.one_more") : t("atlante.calendar.more", { count: more })}
        </button>
      )}
      {quickAdd?.(key)}
    </div>
  );
});

/** The month or the week, as the calendar of Plane: the names of the days on top, then the weeks. */
export const AtlanteCalendarGrid = observer(function AtlanteCalendarGrid(props: Props) {
  const { options, today } = props;
  const anchor = new Date(`${options.anchor}T12:00:00`);
  const month = options.layout === "mese";
  const weeks = calendarWeeks(options.layout, anchor, options.weekends);
  const columns = options.weekends ? "grid-cols-7" : "grid-cols-5";

  return (
    <div
      className="flex flex-col overflow-hidden rounded-lg border border-subtle bg-surface-1"
      data-atlante="calendar-grid"
    >
      <div className={cn("grid divide-x-[0.5px] divide-subtle-1 border-b border-subtle-1 bg-layer-1", columns)}>
        {month
          ? weeks[0].map((day) => (
              <span
                key={isoDay(day)}
                className="flex h-10 items-center justify-end px-3.5 text-13 font-medium text-secondary capitalize"
              >
                {shortDayName(day)}
              </span>
            ))
          : weeks[0].map((day) => (
              <span
                key={isoDay(day)}
                className="flex h-10 items-center justify-between gap-1.5 px-3.5 text-13 font-medium text-secondary"
              >
                <span className="text-tertiary">{shortDayName(day)}</span>
                <TodayNumber day={day} today={today} big />
              </span>
            ))}
      </div>
      {weeks.map((week) => (
        <div
          key={isoDay(week[0])}
          className={cn(
            "grid divide-x-[0.5px] divide-subtle-1 border-t-[0.5px] border-subtle-1 first:border-t-0",
            columns
          )}
        >
          {week.map((day) => (
            <Day
              key={isoDay(day)}
              {...props}
              day={day}
              month={month}
              inMonth={!month || day.getMonth() === anchor.getMonth()}
            />
          ))}
        </div>
      ))}
    </div>
  );
});
