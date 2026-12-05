/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { isEmpty } from "lodash-es";
import type { EIssuesStoreType } from "@plane/types";
import { useIssues } from "@/hooks/store/use-issues";

/** Plane's "Filtri" of a page (client, project, phase, urgency...) as its lists send them to the server
 * (?filters=), for Atlante's views of the same page: Il tuo lavoro and the calendars (compito 03, pezzo 3). */
export function usePlaneFilters(storeType: EIssuesStoreType.PROFILE | EIssuesStoreType.PROJECT): string | undefined {
  const { issuesFilter } = useIssues(storeType);
  const rich = issuesFilter?.issueFilters?.richFilters;
  return rich && !isEmpty(rich) ? JSON.stringify(rich) : undefined;
}
