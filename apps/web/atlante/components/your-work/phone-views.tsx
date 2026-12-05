/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { CalendarLayoutOutline } from "@makeplane/propel/icons";
import { EIssueFilterType } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { EIssueLayoutTypes, EIssuesStoreType } from "@plane/types";
import { IssueLayoutIcon } from "@/components/issues/issue-layouts/layout-icon";
import { useIssues } from "@/hooks/store/use-issues";
import { yourWorkOptions } from "@/atlante/your-work-options";

const VIEWS = [EIssueLayoutTypes.LIST, EIssueLayoutTypes.KANBAN, EIssueLayoutTypes.CALENDAR] as const;

/** On the phone, in the view Calendar of Il tuo lavoro (gen10.py, calendario_390): one button with the calendar in
 * the top bar, instead of Plane's row of tabs, Layout and Visualizza; it opens Elenco, Bacheca and Calendario. */
export const AtlanteYourWorkPhoneViews = observer(function AtlanteYourWorkPhoneViews(props: {
  workspaceSlug: string;
  userId: string;
}) {
  const { workspaceSlug, userId } = props;
  const { t } = useTranslation();
  const {
    issuesFilter: { issueFilters, updateFilters },
  } = useIssues(EIssuesStoreType.PROFILE);
  const chosen = yourWorkOptions.calendar ? EIssueLayoutTypes.CALENDAR : issueFilters?.displayFilters?.layout;
  const choose = (layout: EIssueLayoutTypes) => {
    yourWorkOptions.setCalendar(layout === EIssueLayoutTypes.CALENDAR);
    if (layout !== EIssueLayoutTypes.CALENDAR && layout !== issueFilters?.displayFilters?.layout)
      void updateFilters(workspaceSlug, undefined, EIssueFilterType.DISPLAY_FILTERS, { layout }, userId);
  };

  return (
    <Menu>
      <MenuTrigger
        render={
          <IconButton
            variant="ghost"
            size="md"
            aria-label={t("atlante.your_work.views.title")}
            icon={<Icon icon={<CalendarLayoutOutline className="size-4 text-secondary" />} />}
            data-atlante="your-work-phone-views"
          />
        }
      />
      <MenuContent side="bottom" align="end">
        {VIEWS.map((layout) => (
          <MenuItem
            key={layout}
            label={t(`atlante.your_work.views.${layout}`)}
            icon={<Icon icon={<IssueLayoutIcon layout={layout} className="size-3" />} />}
            selected={layout === chosen}
            onClick={() => choose(layout)}
          />
        ))}
      </MenuContent>
    </Menu>
  );
});
