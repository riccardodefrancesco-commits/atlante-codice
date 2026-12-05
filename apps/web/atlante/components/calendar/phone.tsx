/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { calendarTitle, calendarWeeks, isoDay, longDay, shiftAnchor, shortDayName, toDay } from "@/atlante/calendar";
import type { TCalendarOptions, TCalendarWhich } from "@/atlante/calendar-options";
import type { TAtlanteCalendarEntry } from "@/atlante/types";
import { AtlanteCalendarBlock } from "./block";

type Props = {
  options: TCalendarOptions;
  days: Map<string, TAtlanteCalendarEntry[]>;
  today: string;
  onOpen: (entry: TAtlanteCalendarEntry) => void;
  quickAdd?: (day: string) => ReactNode;
};

/** The calendar on the phone, as Plane's (gen10.py, calendario_390): the month with the numbers in circles (full
 * for today or the chosen day) and a dot for each task, red if late; under it the tasks of the chosen day. */
export const AtlanteCalendarPhone = observer(function AtlanteCalendarPhone(props: Props) {
  const { options, days, today, onOpen, quickAdd } = props;
  const { t } = useTranslation();
  const anchor = new Date(`${options.anchor}T12:00:00`);
  const weeks = calendarWeeks("mese", anchor, options.weekends);
  const inMonth = (day: string) => toDay(day).getMonth() === anchor.getMonth();
  const chosen =
    options.chosen && inMonth(options.chosen)
      ? options.chosen
      : inMonth(today)
        ? today
        : isoDay(new Date(anchor.getFullYear(), anchor.getMonth(), 1));
  const visible = (entry: TAtlanteCalendarEntry) =>
    (options.showDone || entry.state !== "fatta") && (options.showComing || entry.state !== "arrivo");
  const list = (days.get(chosen) ?? []).filter(visible);
  const move = (step: number) => options.goTo(isoDay(shiftAnchor("mese", anchor, step)));

  return (
    <div className="flex flex-col gap-3.5 px-4 py-3.5" data-atlante="calendar-phone">
      <div className="flex items-center justify-between gap-2">
        <span className="flex items-center gap-1.5 text-body-md-semibold whitespace-nowrap">
          <button type="button" onClick={() => move(-1)} aria-label={t("atlante.calendar.previous")}>
            <ChevronLeftOutline width={16} height={16} className="text-secondary" />
          </button>
          {calendarTitle("mese", anchor, false)}
          <button type="button" onClick={() => move(1)} aria-label={t("atlante.calendar.next")}>
            <ChevronRightOutline width={16} height={16} className="text-secondary" />
          </button>
        </span>
        <Tabs
          variant="contained"
          value={options.which}
          onValueChange={(value) => options.setWhich(value as TCalendarWhich)}
        >
          <TabsList>
            <Tab value="consegna" label={t("atlante.calendar.delivery")} />
            <Tab value="pubblicazione" label={t("atlante.calendar.publication_short")} />
          </TabsList>
        </Tabs>
      </div>
      <div className={cn("grid gap-y-1.5", options.weekends ? "grid-cols-7" : "grid-cols-5")}>
        {weeks[0].map((day) => (
          <span key={isoDay(day)} className="pb-1 text-center text-caption-sm-regular text-tertiary">
            {shortDayName(day)}
          </span>
        ))}
        {weeks.flat().map((day) => {
          const key = isoDay(day);
          const entries = (days.get(key) ?? []).filter(visible);
          const isChosen = key === chosen;
          const isToday = key === today;
          return (
            <button
              key={key}
              type="button"
              onClick={() => options.choose(key)}
              className="flex h-10 flex-col items-center gap-[3px]"
              data-atlante="calendar-phone-day"
              data-day={key}
            >
              <span
                className={cn("flex size-7 items-center justify-center rounded-full text-13", {
                  "bg-accent-primary font-medium text-on-color": isChosen,
                  "bg-accent-primary/10 font-medium text-accent-primary": isToday && !isChosen,
                  "text-tertiary": !inMonth(key) && !isChosen,
                })}
              >
                {day.getDate()}
              </span>
              <span className="flex h-[5px] gap-0.5">
                {entries.slice(0, 3).map((entry) => (
                  <span
                    key={entry.id}
                    className={cn(
                      "size-[5px] rounded-full",
                      entry.state === "rit" ? "bg-danger-primary" : "bg-current text-tertiary"
                    )}
                  />
                ))}
              </span>
            </button>
          );
        })}
      </div>
      <div className="flex flex-col gap-2 border-t border-subtle pt-3">
        <span className="flex items-center gap-2 text-body-md-semibold">
          {longDay(toDay(chosen))}
          <span className="text-body-sm-regular text-tertiary">{list.length}</span>
        </span>
        <div className="flex flex-col gap-1.5">
          {list.map((entry) => (
            <AtlanteCalendarBlock
              key={entry.id}
              entry={entry}
              shown={options.shown}
              draggable={false}
              onOpen={onOpen}
              phone
            />
          ))}
        </div>
        {quickAdd?.(chosen)}
      </div>
    </div>
  );
});
