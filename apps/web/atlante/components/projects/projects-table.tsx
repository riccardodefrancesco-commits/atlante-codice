/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ChevronRightOutline, SortAscendingOutline, SortDescendingOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TProject } from "@plane/types";
import { cn } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { ClientCodeChip } from "@/atlante/components/client-badge";
import { useAtlanteClientPermissions } from "@/atlante/hooks/use-client-permissions";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";
import { personName } from "@/atlante/person-name";
import type { TProjectsGroupOf, TProjectsOptions, TProjectsSort, TProjectItem } from "@/atlante/projects-list";
import { AtlanteClientSymbol } from "./client-mark";
import { ArchivedActions, ProgressBar, ProjectKind, ProjectPeople, useOpenProject } from "./project-card";

const COLUMNS: { key: TProjectsSort; label: string; className: string }[] = [
  { key: "nome", label: "project", className: "min-w-[200px] flex-[2.4]" },
  { key: "cliente", label: "client", className: "w-[140px] shrink-0" },
  { key: "tipo", label: "kind_short", className: "w-[110px] shrink-0" },
  { key: "account", label: "account", className: "w-[130px] shrink-0" },
  { key: "aperte", label: "open_column", className: "w-[64px] shrink-0" },
  { key: "ritardo", label: "late_column", className: "w-[76px] shrink-0" },
  { key: "uscita", label: "release_column", className: "w-[116px] shrink-0" },
  { key: "avanzamento", label: "progress_column", className: "w-[200px] shrink-0" },
  { key: "persone", label: "people", className: "w-[84px] shrink-0" },
];

const Row = observer(function Row(props: { item: TProjectItem; showClient: boolean; isAdmin: boolean }) {
  const { item, showClient, isAdmin } = props;
  const { project, row } = item;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const { open, joinModal } = useOpenProject(project as TProject, row);
  const account = row.account ? getUserDetails(row.account) : undefined;
  const archived = !!project.archived_at;
  return (
    <>
      <div
        className={cn(
          "relative flex h-11 items-center gap-3 border-b border-subtle px-6 text-body-xs-regular text-primary",
          archived ? "opacity-70" : "hover:bg-layer-transparent-hover"
        )}
        data-atlante="project-row"
        data-project={project.name}
      >
        {/* The whole row opens the project: a button under the cells, which let the clicks through. */}
        {!archived && (
          <button
            type="button"
            aria-label={project.name}
            onClick={open}
            className="absolute inset-0 z-0 cursor-pointer focus-visible:outline-2 focus-visible:outline-accent-strong"
            data-atlante="project-row-open"
          />
        )}
        <span className={cn("pointer-events-none relative flex min-w-0 items-center gap-2.5", COLUMNS[0].className)}>
          {row.client ? (
            <AtlanteClientSymbol client={row.client} size={28} />
          ) : (
            // Without a client an empty grey square, so the names stay in a column (prova del pezzo 6).
            <span
              className="size-7 shrink-0 bg-layer-3"
              style={{ borderRadius: 4 }}
              data-atlante="client-symbol-empty"
            />
          )}
          <span className="truncate font-medium">{project.name}</span>
          {archived && (
            <span className="shrink-0 text-caption-sm-medium text-tertiary">{t("atlante.projects.archived")}</span>
          )}
        </span>
        {showClient && (
          <span className={cn("pointer-events-none relative flex min-w-0 items-center", COLUMNS[1].className)}>
            {row.client ? <ClientCodeChip client={row.client} label={row.client.name} /> : null}
          </span>
        )}
        <span className={cn("pointer-events-none relative", COLUMNS[2].className)}>
          <ProjectKind kind={row.kind} />
        </span>
        <span className={cn("pointer-events-none relative flex min-w-0 items-center gap-1.5", COLUMNS[3].className)}>
          {account && (
            <>
              <AtlantePersonAvatar id={row.account} size="xs" />
              <span className="truncate">{account.first_name || personName(account)}</span>
            </>
          )}
        </span>
        {/* A guest who sees only their own tasks: empty cells, as on the cards, not "0" and "Nessuna" (riprova del
            pezzo 6). */}
        <span className={cn("pointer-events-none relative", COLUMNS[4].className)} data-atlante="project-row-numbers">
          {row.limited ? null : row.open}
        </span>
        <span
          className={cn(
            "pointer-events-none relative",
            COLUMNS[5].className,
            row.late ? "text-danger-primary" : "text-placeholder"
          )}
        >
          {row.limited ? null : row.late}
        </span>
        <span
          className={cn("pointer-events-none relative", COLUMNS[6].className, !row.release_text && "text-placeholder")}
        >
          {row.limited ? null : (row.release_text ?? t("atlante.projects.no_release"))}
        </span>
        <span className={cn("pointer-events-none relative flex items-center gap-2.5", COLUMNS[7].className)}>
          {!row.limited && <ProgressBar row={row} short />}
        </span>
        <span className={cn("relative flex items-center", COLUMNS[8].className, !archived && "pointer-events-none")}>
          {archived ? (
            <ArchivedActions project={project as TProject} isAdmin={isAdmin} />
          ) : (
            <ProjectPeople ids={row.people} />
          )}
        </span>
      </div>
      {joinModal}
    </>
  );
});

const GroupRow = observer(function GroupRow({ group, kindGroups }: { group: TProjectsGroupOf; kindGroups: boolean }) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  // A guest does not open the client sheet: no link to a closed page (prova del pezzo 6).
  const { canView } = useAtlanteClientPermissions();
  const count = t("atlante.projects.count", { count: group.items.length });
  return (
    <div
      className="flex h-10 items-center gap-2 border-b border-subtle bg-layer-1 px-6 text-body-xs-medium text-primary"
      data-atlante="project-group"
    >
      {group.client ? (
        <>
          <AtlanteClientSymbol client={group.client} size={22} />
          <ClientCodeChip client={group.client} />
          <span className="font-semibold">{group.client.name}</span>
        </>
      ) : (
        <span className="font-semibold">
          {kindGroups ? (group.kind ?? t("atlante.projects.no_kind")) : t("atlante.projects.no_client")}
        </span>
      )}
      <span className="font-regular text-tertiary">{count}</span>
      {group.client && canView && (
        <Link
          href={`/${workspaceSlug}/clients/${group.client.id}`}
          className="ml-auto flex items-center gap-1 text-accent-primary hover:underline"
          data-atlante="project-group-client"
        >
          {t("atlante.projects.client_sheet")}
          <ChevronRightOutline width={13} height={13} />
        </Link>
      )}
    </div>
  );
});

/** The view Elenco: one row for project, grouped by client at the start; a click on the title of a column orders
 * by it. The column Cliente is there when the projects are not grouped by client. */
export const AtlanteProjectsTable = observer(function AtlanteProjectsTable(props: {
  groups: TProjectsGroupOf[];
  options: TProjectsOptions;
  isAdmin: boolean;
}) {
  const { groups, options, isAdmin } = props;
  const { t } = useTranslation();
  const byClient = options.listGroups === "cliente";
  const columns = COLUMNS.filter((column) => column.key !== "cliente" || !byClient);
  return (
    <div className="min-h-0 flex-1 overflow-auto" data-atlante="projects-table">
      <div className="min-w-[1080px]">
        <div className="sticky top-0 z-[1] flex h-9 items-center gap-3 border-b border-subtle bg-surface-1 px-6">
          {columns.map((column) => {
            const on = options.sort === column.key;
            const Arrow = options.sortDown ? SortDescendingOutline : SortAscendingOutline;
            return (
              <button
                key={column.key}
                type="button"
                onClick={() => options.sortBy(column.key)}
                className={cn(
                  "flex items-center gap-1 text-left text-caption-md-medium whitespace-nowrap",
                  on ? "text-primary" : "text-secondary hover:text-primary",
                  column.className
                )}
                data-atlante={`projects-sort-${column.key}`}
                data-on={on}
              >
                {t(`atlante.projects.${column.label}`)}
                {on && <Arrow width={12} height={12} className="text-tertiary" />}
              </button>
            );
          })}
        </div>
        {groups.map((group) => (
          <div key={group.key}>
            {options.listGroups !== "nessuno" && <GroupRow group={group} kindGroups={options.listGroups === "tipo"} />}
            {group.items.map((item) => (
              <Row key={item.project.id} item={item} showClient={!byClient} isAdmin={isAdmin} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
});
