/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The Account of a project (decision of 28 October, compito 03): obligatory in the Nuovo progetto window.
 */

import { EUserPermissions } from "@plane/constants";

type TMemberDetails = { role: number | string; is_active?: boolean } | null;

/** The people who can be the Account: active members of the workspace, never guests. */
export function teamMemberIds(ids: string[], details: (id: string) => TMemberDetails): string[] {
  return ids.filter((id) => {
    const member = details(id);
    return !!member && member.is_active !== false && Number(member.role) >= EUserPermissions.MEMBER;
  });
}

/** What Plane's create view reads (apps/api/plane/atlante/project_account.py). */
export const ACCOUNT_FIELD = "atlante_account";
