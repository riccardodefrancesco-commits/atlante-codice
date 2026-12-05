/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Outlet } from "react-router";
// components
// ATLANTE: the list of the notices of Atlante (pezzo 5): sentences in Italian, groups by day, filters
import { AtlanteNotificationsList } from "@/atlante/components/notifications/list";

export default function ProjectInboxIssuesLayout() {
  return (
    <div className="relative flex h-full w-full items-center overflow-hidden">
      <AtlanteNotificationsList />
      {/* ATLANTE: Atlante notifications list */}
      <div className="h-full w-full overflow-hidden overflow-y-auto">
        <Outlet />
      </div>
    </div>
  );
}
