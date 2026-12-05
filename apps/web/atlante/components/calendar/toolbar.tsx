/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { ChevronDownOutline, ChevronLeftOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { calendarTitle, isoDay, monthName, shiftAnchor } from "@/atlante/calendar";
import type { TCalendarLayout } from "@/atlante/calendar";
import type { TCalendarOptions, TCalendarWhich } from "@/atlante/calendar-options";

/** A choice in the bar: a button with what is chosen, a menu with the others. */
export function CalendarChoice<T extends string>(props: {
  label: string;
  value: T;
  items: { value: T; label: string }[];
  onChange: (value: T) => void;
  name: string;
}) {
  const { label, value, items, onChange, name } = props;
  return (
    <Menu>
      <MenuTrigger
        render={
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={label}
            icon={<ChevronDownOutline width={14} height={14} />}
            iconPosition="end"
            data-atlante={name}
          />
        }
      />
      <MenuContent side="bottom" align="end">
        {items.map((item) => (
          <MenuItem
            key={item.value}
            label={item.label}
            selected={item.value === value}
            onClick={() => onChange(item.value)}
          />
        ))}
      </MenuContent>
    </Menu>
  );
}

/** The month picker of the title, as Plane's (months-dropdown.tsx): the year with its arrows, the twelve months. */
const MonthPicker = observer(function MonthPicker({ options }: { options: TCalendarOptions }) {
  const anchor = new Date(`${options.anchor}T12:00:00`);
  const [year, setYear] = useState(anchor.getFullYear());
  const title = calendarTitle(options.layout, anchor, options.weekends);
  return (
    <Popover onOpenChange={(open) => open && setYear(anchor.getFullYear())}>
      <PopoverTrigger
        render={
          <button
            type="button"
            className="flex items-center gap-1 text-h6-semibold text-primary"
            data-atlante="calendar-title"
          />
        }
      >
        {title}
        <ChevronDownOutline width={14} height={14} className="text-tertiary" />
      </PopoverTrigger>
      <PopoverContent side="bottom" align="start">
        <div className="flex w-56 flex-col gap-2 p-2">
          <div className="flex items-center justify-between">
            <button type="button" onClick={() => setYear(year - 1)} className="text-secondary hover:text-primary">
              <ChevronLeftOutline width={14} height={14} />
            </button>
            <span className="text-body-sm-medium">{year}</span>
            <button type="button" onClick={() => setYear(year + 1)} className="text-secondary hover:text-primary">
              <ChevronRightOutline width={14} height={14} />
            </button>
          </div>
          <div className="grid grid-cols-4 gap-1">
            {Array.from({ length: 12 }, (_, month) => new Date(year, month, 1)).map((day) => (
              <button
                key={day.getMonth()}
                type="button"
                onClick={() => options.goTo(isoDay(day))}
                className={cn("rounded-sm px-2 py-1.5 text-caption-md-regular hover:bg-layer-transparent-hover", {
                  "bg-accent-primary text-on-color hover:bg-accent-primary":
                    day.getMonth() === anchor.getMonth() && year === anchor.getFullYear(),
                })}
              >
                {monthName(day).slice(0, 3)}
              </button>
            ))}
          </div>
        </div>
      </PopoverContent>
    </Popover>
  );
});

type Props = {
  options: TCalendarOptions;
  today: string;
  /** The filters of this calendar: kind of work, person, the tasks on the way. */
  filters?: ReactNode;
};

/** The bar above the calendar (gen10.py, strumenti): the arrows and the month on the left; on the right the
 * things changed often: "Date di: Consegna · Pubblicazione", the filters, "Oggi", "Mese · Settimana". */
export const AtlanteCalendarToolbar = observer(function AtlanteCalendarToolbar(props: Props) {
  const { options, today, filters } = props;
  const { t } = useTranslation();
  const anchor = new Date(`${options.anchor}T12:00:00`);
  const move = (step: number) => options.goTo(isoDay(shiftAnchor(options.layout, anchor, step)));

  return (
    <div className="mb-3 flex flex-wrap items-center justify-between gap-3" data-atlante="calendar-toolbar">
      <span className="flex items-center gap-1.5">
        <button
          type="button"
          onClick={() => move(-1)}
          className="flex size-6 items-center justify-center rounded-sm text-secondary hover:bg-layer-transparent-hover"
          aria-label={t("atlante.calendar.previous")}
        >
          <ChevronLeftOutline width={16} height={16} />
        </button>
        <button
          type="button"
          onClick={() => move(1)}
          className="flex size-6 items-center justify-center rounded-sm text-secondary hover:bg-layer-transparent-hover"
          aria-label={t("atlante.calendar.next")}
        >
          <ChevronRightOutline width={16} height={16} />
        </button>
        <MonthPicker options={options} />
      </span>
      <span className="flex flex-wrap items-center gap-2.5">
        <span className="flex items-center gap-1">
          <span className="text-caption-md-regular whitespace-nowrap text-tertiary">
            {t("atlante.calendar.dates_of")}
          </span>
          <Tabs
            variant="contained"
            value={options.which}
            onValueChange={(value) => options.setWhich(value as TCalendarWhich)}
          >
            <TabsList>
              <Tab value="consegna" label={t("atlante.calendar.delivery")} />
              <Tab value="pubblicazione" label={t("atlante.calendar.publication")} />
            </TabsList>
          </Tabs>
        </span>
        {filters}
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          label={t("atlante.calendar.today")}
          onClick={() => options.goToToday(today)}
        />
        <CalendarChoice<TCalendarLayout>
          name="calendar-layout"
          label={options.layout === "mese" ? t("atlante.calendar.month") : t("atlante.calendar.week")}
          value={options.layout}
          items={[
            { value: "mese", label: t("atlante.calendar.month") },
            { value: "settimana", label: t("atlante.calendar.week") },
          ]}
          onChange={(layout) => options.setLayout(layout)}
        />
      </span>
    </div>
  );
});

/** "Mostra quelle in arrivo" (Il tuo lavoro). */
export const ComingToggle = observer(function ComingToggle({ options }: { options: TCalendarOptions }) {
  const { t } = useTranslation();
  return (
    <span className="whitespace-nowrap" data-atlante="calendar-coming">
      <Checkbox
        label={t("atlante.calendar.show_coming")}
        checked={options.showComing}
        onCheckedChange={(value) => options.setShowComing(value === true)}
      />
    </span>
  );
});
