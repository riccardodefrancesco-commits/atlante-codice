/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TCalendarOptions, TCalendarShown } from "@/atlante/calendar-options";

type Props = {
  options: TCalendarOptions;
  /** What a task of this calendar can show: the client in Il tuo lavoro, the person in the project. */
  items: TCalendarShown[];
  /** "Mostra le fatte": done in Il tuo lavoro means the person finished their part. */
  doneHint: string;
};

/** "Visualizza" of a calendar (gen10.py, menu_visualizza): what each task shows, the done ones, Saturday and
 * Sunday. The things chosen once; the ones changed often stay in the bar. */
export const AtlanteCalendarDisplayOptions = observer(function AtlanteCalendarDisplayOptions(props: Props) {
  const { options, items, doneHint } = props;
  const { t } = useTranslation();
  return (
    <div className="flex w-[276px] flex-col gap-2.5 p-1" data-atlante="calendar-display">
      <span className="text-caption-md-semibold text-tertiary">{t("atlante.calendar.display.on_task")}</span>
      <div className="flex flex-wrap gap-1.5">
        {items.map((item) => {
          const on = options.shown.includes(item);
          return (
            <button
              key={item}
              type="button"
              onClick={() => options.toggleShown(item)}
              className={cn("h-6 rounded-sm border px-2 text-caption-md-regular", {
                "border-accent-strong bg-accent-primary text-on-color": on,
                "border-subtle-1 text-secondary hover:bg-layer-transparent-hover": !on,
              })}
              aria-pressed={on}
              data-atlante="calendar-shown"
            >
              {t(`atlante.calendar.display.${item}`)}
            </button>
          );
        })}
      </div>
      <span className="text-caption-sm-regular text-tertiary">{t("atlante.calendar.display.phase_hint")}</span>
      <span className="border-t border-subtle" />
      <span className="text-caption-md-semibold text-tertiary">{t("atlante.calendar.display.in_calendar")}</span>
      <span className="flex flex-col gap-0.5">
        <Checkbox
          label={t("atlante.calendar.display.show_done")}
          checked={options.showDone}
          onCheckedChange={(value) => options.setShowDone(value === true)}
        />
        <span className="pl-6 text-caption-sm-regular text-tertiary">{doneHint}</span>
      </span>
      <span className="flex flex-col gap-0.5">
        <Checkbox
          label={t("atlante.calendar.display.weekends")}
          checked={options.weekends}
          onCheckedChange={(value) => options.setWeekends(value === true)}
        />
        <span className="pl-6 text-caption-sm-regular text-tertiary">
          {t("atlante.calendar.display.weekends_hint")}
        </span>
      </span>
      <span className="border-t border-subtle" />
      <span className="text-caption-sm-regular text-tertiary">{t("atlante.calendar.display.only_you")}</span>
    </div>
  );
});
