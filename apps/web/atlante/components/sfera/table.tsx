/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { orderBy } from "lodash-es";
import { observer } from "mobx-react";
import { ChevronDownOutline, ChevronUpOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { useProjectState } from "@/hooks/store/use-project-state";
import { ClientCodeChip } from "@/atlante/components/client-badge";
import { AtlanteUrgencyBadge } from "@/atlante/components/phases/urgency-select";
import { DueChip } from "@/atlante/components/home/shared";
import { useAtlanteClient } from "@/atlante/hooks/use-atlante-client";
import type { TSferaOptions, TSferaSort } from "@/atlante/sfera-options";
import type { TAtlanteBoardIssue } from "@/atlante/types";
import { CalendarChoice } from "@/atlante/components/calendar/toolbar";
import { Person, Phase, Published, useCode } from "./list";
import { MomentIcon, OPEN_MOMENTS } from "./moments";
import { isLate } from "@/atlante/sfera";

const COLUMNS: { key: TSferaSort; width: string }[] = [
  { key: "task", width: "minmax(320px,1fr)" },
  { key: "cliente", width: "140px" },
  { key: "fase", width: "190px" },
  { key: "momento", width: "170px" },
  { key: "persona", width: "150px" },
  { key: "consegna", width: "120px" },
  { key: "pubblicazione", width: "120px" },
  { key: "urgenza", width: "150px" },
];
const PRIORITY = { urgent: 0, high: 1, medium: 2, low: 3, none: 4 } as Record<string, number>;
const MOMENT_ORDER = [...OPEN_MOMENTS, "fatto"];

/** "Ordina per", on the left under the bar (Consegna at the start). */
export const SortChoice = observer(function SortChoice({ options }: { options: TSferaOptions }) {
  const { t } = useTranslation();
  return (
    <CalendarChoice<TSferaSort>
      name="sfera-sort"
      label={t("atlante.sfera.table.sort_by", { column: t(`atlante.sfera.table.${options.sort}`).toLowerCase() })}
      value={options.sort}
      items={COLUMNS.map((column) => ({ value: column.key, label: t(`atlante.sfera.table.${column.key}`) }))}
      onChange={(value) => {
        options.sortBy(value);
        if (options.sortDown) options.sortBy(value);
      }}
    />
  );
});

/** The Table of the Sfera (regole_sfera.py): Task, Cliente, Fase, Momento, Chi ci lavora, Consegna, Pubblicazione,
 * Urgenza, as Plane's table; a click on a header orders by it, a second click turns the order around. */
export const AtlanteSferaTable = observer(function AtlanteSferaTable(props: {
  issues: TAtlanteBoardIssue[];
  options: TSferaOptions;
  today: string;
  onOpen: (issue: TAtlanteBoardIssue) => void;
}) {
  const { issues, options, today, onOpen } = props;
  const { t } = useTranslation();
  const code = useCode();
  const { getClientById } = useAtlanteClient();
  const { getStateById } = useProjectState();
  const { getUserDetails } = useMember();
  const valueOf = (issue: TAtlanteBoardIssue): string | number => {
    switch (options.sort) {
      case "task":
        return code(issue);
      case "cliente":
        return getClientById(issue.atlante_client_id)?.name ?? "~";
      case "fase":
        return getStateById(issue.state_id)?.name ?? "~";
      case "momento":
        return MOMENT_ORDER.indexOf(issue.atlante_moment);
      case "persona":
        return getUserDetails(issue.assignee_ids?.[0] ?? "")?.display_name ?? "~";
      case "pubblicazione":
        return issue.atlante_publish_date ?? "9999";
      case "urgenza":
        return PRIORITY[issue.priority ?? "none"] ?? 9;
      default:
        return issue.target_date ?? "9999";
    }
  };
  const rows = orderBy(
    issues,
    [valueOf, (issue) => issue.target_date ?? "9999"],
    [options.sortDown ? "desc" : "asc", "asc"]
  );
  const grid = { gridTemplateColumns: COLUMNS.map((column) => column.width).join(" ") };

  return (
    <div
      className="min-w-fit overflow-hidden rounded-[10px] border border-subtle bg-surface-1"
      data-atlante="sfera-table"
    >
      <div className="grid h-10 items-stretch border-b border-subtle bg-layer-1" style={grid}>
        {COLUMNS.map((column) => (
          <button
            key={column.key}
            type="button"
            onClick={() => options.sortBy(column.key)}
            className="flex items-center justify-between gap-1 border-r border-subtle px-3 text-left text-caption-md-medium text-tertiary last:border-r-0 hover:bg-layer-transparent-hover"
            data-atlante="sfera-table-head"
          >
            {t(`atlante.sfera.table.${column.key}`)}
            {options.sort === column.key &&
              (options.sortDown ? (
                <ChevronUpOutline width={12} height={12} />
              ) : (
                <ChevronDownOutline width={12} height={12} />
              ))}
          </button>
        ))}
      </div>
      {rows.map((issue) => {
        const client = getClientById(issue.atlante_client_id);
        return (
          <button
            key={issue.id}
            type="button"
            onClick={() => onOpen(issue)}
            className="grid h-11 w-full items-center border-b border-subtle text-left last:border-b-0 hover:bg-layer-transparent-hover"
            style={grid}
            data-atlante="sfera-table-row"
          >
            <span className="flex min-w-0 items-center gap-3 px-3">
              <span className="min-w-16 shrink-0 font-code text-caption-md-regular whitespace-nowrap text-tertiary">
                {code(issue)}
              </span>
              <span className="truncate text-body-sm-regular text-primary">{issue.name}</span>
            </span>
            <span className="px-3">{client && <ClientCodeChip client={client} />}</span>
            <span className="min-w-0 px-3">
              <Phase issue={issue} />
            </span>
            <span className={cn("flex items-center gap-1.5 px-3 text-body-sm-regular")}>
              <MomentIcon moment={issue.atlante_moment} className="size-3.5" />
              {t(`atlante.sfera.moments.${issue.atlante_moment}`)}
            </span>
            <span className="min-w-0 px-3">
              <Person id={issue.assignee_ids?.[0]} />
            </span>
            <span className="px-3">
              <DueChip due={issue.target_date ?? null} late={isLate(issue, today)} />
            </span>
            <span className="px-3">
              <Published day={issue.atlante_publish_date} />
            </span>
            <span className="px-3">
              <AtlanteUrgencyBadge priority={issue.priority ?? "none"} short />
            </span>
          </button>
        );
      })}
    </div>
  );
});
