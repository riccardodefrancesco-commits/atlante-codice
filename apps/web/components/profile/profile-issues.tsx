/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React, { useEffect } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
// plane imports
import { ISSUE_DISPLAY_FILTERS_BY_PAGE } from "@plane/constants";
import { EIssuesStoreType } from "@plane/types";
// components
import { ProfileIssuesKanBanLayout } from "@/components/issues/issue-layouts/kanban/roots/profile-issues-root";
import { ProfileIssuesListLayout } from "@/components/issues/issue-layouts/list/roots/profile-issues-root";
import { IssuePeekOverview } from "@/components/issues/peek-overview";
import { WorkspaceLevelWorkItemFiltersHOC } from "@/components/work-item-filters/filters-hoc/workspace-level";
import { WorkItemFiltersRow } from "@/components/work-item-filters/filters-row";
// hooks
import { useIssues } from "@/hooks/store/use-issues";
import { IssuesStoreContext } from "@/hooks/use-issue-layout-store";
import { AtlanteYourWorkList } from "@/atlante/components/your-work/list"; // ATLANTE: Atlante part used below
import { AtlanteYourWorkCalendar } from "@/atlante/components/calendar/pages"; // ATLANTE: Atlante calendar
import { AtlanteYourWorkBoard } from "@/atlante/components/sfera/your-work-board"; // ATLANTE: Atlante part used below
import { yourWorkOptions } from "@/atlante/your-work-options"; // ATLANTE: Your work views of Atlante

type Props = {
  type: "assigned" | "subscribed" | "created";
};

export const ProfileIssuesPage = observer(function ProfileIssuesPage(props: Props) {
  const { type } = props;
  const { workspaceSlug, userId } = useParams();
  // store hooks
  const {
    issues: { setViewId },
    issuesFilter: { issueFilters, fetchFilters, updateFilterExpression },
  } = useIssues(EIssuesStoreType.PROFILE);
  // derived values
  const activeLayout = issueFilters?.displayFilters?.layout || undefined;

  useEffect(() => {
    if (setViewId) setViewId(type);
  }, [type, setViewId]);

  useSWR(
    workspaceSlug && userId ? `CURRENT_WORKSPACE_PROFILE_ISSUES_${workspaceSlug}_${userId}` : null,
    async () => {
      if (workspaceSlug && userId) {
        await fetchFilters(workspaceSlug, userId);
      }
    },
    { revalidateIfStale: false, revalidateOnFocus: false }
  );

  return (
    <IssuesStoreContext.Provider value={EIssuesStoreType.PROFILE}>
      <WorkspaceLevelWorkItemFiltersHOC
        entityId={userId}
        entityType={EIssuesStoreType.PROFILE}
        filtersToShowByLayout={ISSUE_DISPLAY_FILTERS_BY_PAGE.profile_issues.filters}
        initialWorkItemFilters={issueFilters}
        updateFilters={updateFilterExpression.bind(updateFilterExpression, workspaceSlug, userId)}
        workspaceSlug={workspaceSlug}
      >
        {({ filter: profileWorkItemsFilter }) => (
          <>
            <div className="flex h-full w-full flex-col">
              {profileWorkItemsFilter && <WorkItemFiltersRow filter={profileWorkItemsFilter} />}
              <div className="relative h-full w-full overflow-auto">
                {/* ATLANTE: Il tuo lavoro, view Calendar (screen 3, pezzo 3) */}
                {type === "assigned" && workspaceSlug && userId && yourWorkOptions.calendar ? (
                  <AtlanteYourWorkCalendar workspaceSlug={workspaceSlug.toString()} userId={userId.toString()} />
                ) : activeLayout === "list" ? (
                  // ATLANTE: Il tuo lavoro, list view (screen 3): every task where the person has a part
                  type === "assigned" && workspaceSlug && userId ? (
                    <AtlanteYourWorkList workspaceSlug={workspaceSlug.toString()} userId={userId.toString()} />
                  ) : (
                    <ProfileIssuesListLayout />
                  )
                ) : activeLayout === "kanban" ? (
                  // ATLANTE: Il tuo lavoro, view Board by moment (screen 3, pezzo 4)
                  type === "assigned" && workspaceSlug && userId ? (
                    <AtlanteYourWorkBoard workspaceSlug={workspaceSlug.toString()} userId={userId.toString()} />
                  ) : (
                    <ProfileIssuesKanBanLayout />
                  )
                ) : null}
              </div>
            </div>
            {/* peek overview */}
            <IssuePeekOverview />
          </>
        )}
      </WorkspaceLevelWorkItemFiltersHOC>
    </IssuesStoreContext.Provider>
  );
});
