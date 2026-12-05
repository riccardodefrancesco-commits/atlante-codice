/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { sortBy } from "lodash-es";
import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { ClientCodeChip } from "@/atlante/components/client-badge";
import { useAtlanteClient, useAtlanteClientsLoader } from "@/atlante/hooks/use-atlante-client";
import type { TSferaGroups, TSferaRows } from "@/atlante/sfera-options";
import type { TAtlanteBoardIssue, TAtlanteMoment } from "@/atlante/types";
import { isLate } from "@/atlante/sfera";
import type { TBoardRow } from "./board";
import { MomentIcon, OPEN_MOMENTS } from "./moments";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";

const NONE = "nessuno";

/** The rows of the Board and the groups of the List: by client (alphabetical, without client last), person (who works
 * on it now), kind of work, project or moment. */
export function useRowsOf() {
  const { t } = useTranslation();
  useAtlanteClientsLoader();
  const { getClientById } = useAtlanteClient();
  const { getUserDetails } = useMember();
  const { getPartialProjectById } = useProject();

  return (issues: TAtlanteBoardIssue[], by: TSferaRows | TSferaGroups, today: string): TBoardRow[] => {
    if (by === "nessuna")
      return [{ key: "tutte", header: null, issues, late: issues.filter((issue) => isLate(issue, today)).length }];
    const keyOf = (issue: TAtlanteBoardIssue): string => {
      if (by === "cliente") return issue.atlante_client_id ?? NONE;
      if (by === "persona") return issue.assignee_ids?.[0] ?? NONE;
      if (by === "tipo") return issue.atlante_work_type ?? NONE;
      if (by === "momento") return issue.atlante_moment;
      return issue.project_id ?? NONE;
    };
    const groups = new Map<string, TAtlanteBoardIssue[]>();
    for (const issue of issues) {
      const key = keyOf(issue);
      groups.set(key, [...(groups.get(key) ?? []), issue]);
    }
    const nameOf = (key: string): string => {
      if (key === NONE)
        return by === "cliente"
          ? t("atlante.sfera.no_client")
          : by === "tipo"
            ? t("atlante.sfera.no_type")
            : t("atlante.sfera.nobody");
      if (by === "cliente") return getClientById(key)?.name ?? "";
      if (by === "persona") {
        const person = getUserDetails(key);
        return person ? person.first_name || person.display_name : "";
      }
      if (by === "tipo") return t(`atlante.work_types.${key}`);
      if (by === "momento") return t(`atlante.sfera.moments.${key}`);
      return getPartialProjectById(key)?.name ?? "";
    };
    const headerOf = (key: string) => {
      const name = <span className="text-body-sm-medium text-primary">{nameOf(key)}</span>;
      if (by === "cliente") {
        const client = getClientById(key);
        return (
          <>
            {client && <ClientCodeChip client={client} />}
            {name}
          </>
        );
      }
      if (by === "persona") {
        const person = getUserDetails(key);
        return (
          <>
            {person && <AtlantePersonAvatar id={key} />}
            {name}
          </>
        );
      }
      if (by === "momento")
        return (
          <>
            <MomentIcon moment={key as TAtlanteMoment} />
            {name}
          </>
        );
      return name;
    };
    const keys =
      by === "momento"
        ? [...OPEN_MOMENTS, "fatto"].filter((key) => groups.has(key))
        : sortBy(Array.from(groups.keys()), [(key) => key === NONE, (key) => nameOf(key).toLowerCase()]);
    return keys.map((key) => {
      const rows = groups.get(key) ?? [];
      return {
        key: `${by}-${key}`,
        header: headerOf(key),
        issues: rows,
        late: rows.filter((issue) => isLate(issue, today)).length,
      };
    });
  };
}
