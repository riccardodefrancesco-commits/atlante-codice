/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { Outlet } from "react-router";
// components
import { AppHeader } from "@/components/core/app-header";
import { ContentWrapper } from "@/components/core/content-wrapper";
// ATLANTE: the list of projects of Atlante (compito 03, pezzo 6) takes the place of Plane's header
import { AtlanteProjectsHeader } from "@/atlante/components/projects/projects-page";

export default function ProjectListLayout() {
  return (
    <>
      {/* ATLANTE: one bar, also on the phone */}
      <AppHeader header={<AtlanteProjectsHeader />} />
      <ContentWrapper>
        <Outlet />
      </ContentWrapper>
    </>
  );
}
