/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { useWorkspaceNotifications } from "@/hooks/store/notifications";
import { atlanteHomeService } from "@/atlante/services/home.service";

/** The key of the number: the page Notifiche reads it again when something is read, put off or archived. */
export const noticesCountKey = (workspaceSlug: string) => ["ATLANTE_NOTICES_COUNT", workspaceSlug];

/** The number on the entry Notifiche of the menu: the unread rows, the same as the tab "Tutte" (Rick, 4 November).
 * Read again also when Plane reads its own number (a new notice, the page back in front). */
export const AtlanteNoticesMenuCount = observer(function AtlanteNoticesMenuCount() {
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { unreadNotificationsCount } = useWorkspaceNotifications();
  const plane =
    (unreadNotificationsCount.total_unread_notifications_count ?? 0) +
    (unreadNotificationsCount.mention_unread_notifications_count ?? 0);
  const { data, mutate } = useSWR(slug ? noticesCountKey(slug) : null, () => atlanteHomeService.getNoticesCount(slug));
  useEffect(() => {
    void mutate();
  }, [plane, mutate]);
  const count = data?.tutte ?? 0;
  if (count <= 0) return null;
  return (
    <span
      className="flex h-5 min-w-5 items-center justify-center rounded-full bg-accent-subtle px-1.5 text-caption-sm-medium text-accent-primary"
      data-atlante="notices-menu-count"
    >
      {count}
    </span>
  );
});
