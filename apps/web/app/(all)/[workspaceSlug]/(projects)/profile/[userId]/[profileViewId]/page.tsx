/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React from "react";
import { useTranslation } from "@plane/i18n"; // ATLANTE: Italian texts
// components
import { PageHead } from "@/components/core/page-title";
import { ProfileIssuesPage } from "@/components/profile/profile-issues";
import type { Route } from "./+types/page";

// ATLANTE: only the valid views now; the title is translated below
const ProfilePageHeader = {
  assigned: "Profile - Assigned",
  created: "Profile - Created",
  subscribed: "Profile - Subscribed",
};

function isValidProfileViewId(viewId: string): viewId is keyof typeof ProfilePageHeader {
  return viewId in ProfilePageHeader;
}

function ProfileIssuesTypePage({ params }: Route.ComponentProps) {
  const { profileViewId } = params;
  const { t } = useTranslation(); // ATLANTE: Italian texts

  if (!isValidProfileViewId(profileViewId)) return null;

  // ATLANTE: the title of the browser tab in Italian, "Il tuo lavoro - Assegnate" (it was "Profile - Assigned")
  const header = `${t("profile.page_label")} - ${t(`profile.tabs.${profileViewId}`)}`;

  return (
    <>
      <PageHead title={header} />
      <ProfileIssuesPage type={profileViewId} />
    </>
  );
}

export default ProfileIssuesTypePage;
