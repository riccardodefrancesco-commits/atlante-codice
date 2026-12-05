/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane imports
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
// hooks
import { useUserPermissions } from "@/hooks/store/user";
// local imports
import { ProjectIssueQuickActions } from "../../quick-action-dropdowns";
import { BaseCalendarRoot } from "../base-calendar-root";
import { AtlanteProjectCalendar } from "@/atlante/components/calendar/pages"; // ATLANTE: Atlante calendar

export const CalendarLayout = observer(function CalendarLayout() {
  // router
  const { workspaceSlug, projectId: routeProjectId } = useParams(); // ATLANTE: projectId
  // hooks
  const { allowPermissions } = useUserPermissions();
  // derived values
  const canEditPropertiesBasedOnProject = (projectId: string) =>
    allowPermissions(
      [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
      EUserPermissionsLevel.PROJECT,
      workspaceSlug?.toString(),
      projectId
    );

  // ATLANTE: the calendar of the project (screen 6, compito 03 pezzo 3): Consegna or Pubblicazione, the person
  if (workspaceSlug && routeProjectId)
    return <AtlanteProjectCalendar workspaceSlug={workspaceSlug.toString()} projectId={routeProjectId.toString()} />;

  return (
    <BaseCalendarRoot
      QuickActions={ProjectIssueQuickActions}
      canEditPropertiesBasedOnProject={canEditPropertiesBasedOnProject}
    />
  );
});
