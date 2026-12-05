/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect } from "react"; // ATLANTE: useEffect
import { observer } from "mobx-react";
import { useParams, usePathname } from "next/navigation"; // ATLANTE: usePathname
// plane constants
import { EIssueFilterType, ISSUE_DISPLAY_FILTERS_BY_PAGE } from "@plane/constants";
// i18n
import { useTranslation } from "@plane/i18n";
// types
import type { IIssueDisplayFilterOptions, IIssueDisplayProperties } from "@plane/types";
import { EIssuesStoreType, EIssueLayoutTypes } from "@plane/types";
// components
import { DisplayFiltersSelection, FiltersDropdown, LayoutSelection } from "@/components/issues/issue-layouts/filters";
import { WorkItemFiltersToggle } from "@/components/work-item-filters/filters-toggle";
import { AtlanteYourWorkDisplayOptions } from "@/atlante/components/your-work/list"; // ATLANTE: Atlante part used below
import { AtlanteYourWorkCalendarDisplay } from "@/atlante/components/calendar/pages"; // ATLANTE: Atlante calendar
import { yourWorkOptions } from "@/atlante/your-work-options"; // ATLANTE: Your work views of Atlante
// hooks
import { useIssues } from "@/hooks/store/use-issues";

export const ProfileIssuesFilter = observer(function ProfileIssuesFilter() {
  // i18n
  const { t } = useTranslation();
  // router
  const { workspaceSlug, userId: routeUserId } = useParams();
  const userId = routeUserId ? routeUserId.toString() : undefined;
  const assigned = usePathname()?.includes("/assigned"); // ATLANTE: Il tuo lavoro
  // store hook
  const {
    issuesFilter: { issueFilters, updateFilters },
  } = useIssues(EIssuesStoreType.PROFILE);
  // derived values
  const activeLayout = issueFilters?.displayFilters?.layout;
  // ATLANTE: Il tuo lavoro has the view Calendar too (pezzo 3), remembered by Atlante for the person
  useEffect(() => {
    if (assigned && userId) yourWorkOptions.load(userId);
  }, [assigned, userId]);
  const calendar = assigned && yourWorkOptions.calendar;

  const handleLayoutChange = useCallback(
    (layout: EIssueLayoutTypes) => {
      if (!workspaceSlug || !userId) return;
      // ATLANTE: the view Calendar of Il tuo lavoro is Atlante's; Elenco and Bacheca stay Plane's layouts
      if (assigned) yourWorkOptions.setCalendar(layout === EIssueLayoutTypes.CALENDAR);
      if (layout === EIssueLayoutTypes.CALENDAR || layout === activeLayout) return;
      updateFilters(workspaceSlug.toString(), undefined, EIssueFilterType.DISPLAY_FILTERS, { layout: layout }, userId);
    },
    [workspaceSlug, updateFilters, userId, assigned, activeLayout] // ATLANTE: assigned, activeLayout
  );

  const handleDisplayFilters = useCallback(
    (updatedDisplayFilter: Partial<IIssueDisplayFilterOptions>) => {
      if (!workspaceSlug || !userId) return;
      updateFilters(
        workspaceSlug.toString(),
        undefined,
        EIssueFilterType.DISPLAY_FILTERS,
        updatedDisplayFilter,
        userId
      );
    },
    [workspaceSlug, updateFilters, userId]
  );

  const handleDisplayProperties = useCallback(
    (property: Partial<IIssueDisplayProperties>) => {
      if (!workspaceSlug || !userId) return;
      updateFilters(workspaceSlug.toString(), undefined, EIssueFilterType.DISPLAY_PROPERTIES, property, userId);
    },
    [workspaceSlug, updateFilters, userId]
  );

  return (
    <div className="relative flex items-center justify-end gap-2">
      <LayoutSelection
        layouts={
          assigned // ATLANTE: Elenco, Bacheca and Calendario in Il tuo lavoro
            ? [EIssueLayoutTypes.LIST, EIssueLayoutTypes.KANBAN, EIssueLayoutTypes.CALENDAR]
            : [EIssueLayoutTypes.LIST, EIssueLayoutTypes.KANBAN]
        }
        onChange={(layout) => handleLayoutChange(layout)}
        selectedLayout={calendar ? EIssueLayoutTypes.CALENDAR : activeLayout} // ATLANTE: calendar
      />
      {userId && <WorkItemFiltersToggle entityType={EIssuesStoreType.PROFILE} entityId={userId} />}
      <FiltersDropdown title={t("common.display")} placement="bottom-end">
        {/* ATLANTE: in the view Calendar of Il tuo lavoro, its own "Visualizza" (pezzo 3) */}
        {calendar ? (
          <AtlanteYourWorkCalendarDisplay />
        ) : (
          <DisplayFiltersSelection
            layoutDisplayFiltersOptions={
              activeLayout ? ISSUE_DISPLAY_FILTERS_BY_PAGE.profile_issues.layoutOptions[activeLayout] : undefined
            }
            displayFilters={issueFilters?.displayFilters ?? {}}
            handleDisplayFiltersUpdate={handleDisplayFilters}
            displayProperties={issueFilters?.displayProperties ?? {}}
            handleDisplayPropertiesUpdate={handleDisplayProperties}
          />
        )}
        {/* ATLANTE: the tasks on the way and the done ones of Il tuo lavoro (screen 3) */}
        {assigned && userId && !calendar && <AtlanteYourWorkDisplayOptions userId={userId} />}
      </FiltersDropdown>
    </div>
  );
});
