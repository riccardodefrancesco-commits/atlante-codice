/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The list of projects (screen 4 of release 0.5, compito 03, pezzo 6; regole_progetti.py of zeta3-progetti): the bar
 * with the search, the two views, Filtri, Visualizza and "Nuovo progetto"; under it the quick filters; then the cards
 * or the list. It takes the place of Plane's page of the projects, with its photos at random.
 */

import { useEffect, useRef, useState } from "react";
import { sortBy } from "lodash-es";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  AddOutline,
  ArchiveOutline,
  BoardLayoutOutline,
  ChevronDownOutline,
  FilterOutline,
  ListLayoutOutline,
  ProjectsOutline,
  SearchOutline,
} from "@makeplane/propel/icons";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TProject } from "@plane/types";
import { cn } from "@plane/utils";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { FiltersDropdown } from "@/components/issues/issue-layouts/filters";
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser, useUserPermissions } from "@/hooks/store/user";
import { useAtlanteClientsLoader } from "@/atlante/hooks/use-atlante-client";
import { personName } from "@/atlante/person-name";
import {
  CARD_SORTS,
  filterProjects,
  GROUPS,
  groupProjects,
  mineIsOn,
  projectsOptions,
  sortProjects,
} from "@/atlante/projects-list";
import type {
  TAtlanteProjectRow,
  TProjectItem,
  TProjectsGroup,
  TProjectsGroupOf,
  TProjectsSort,
} from "@/atlante/projects-list";
import { AtlanteProjectService } from "@/atlante/services/project.service";
import { ClientCodeChip } from "@/atlante/components/client-badge";
import { AtlanteClientSymbol } from "./client-mark";
import { AtlanteProjectCard } from "./project-card";
import { AtlanteProjectsTable } from "./projects-table";

const projectService = new AtlanteProjectService();

const useIsAdmin = () => {
  const { allowPermissions } = useUserPermissions();
  return allowPermissions([EUserPermissions.ADMIN], EUserPermissionsLevel.WORKSPACE);
};

/** The rows of the server joined with Plane's projects. */
export function useProjectItems() {
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { currentWorkspace } = useWorkspace();
  const { fetchProjects, getProjectById, workspaceProjectIds, archivedProjectIds, joinedProjectIds } = useProject();
  useAtlanteClientsLoader();
  useSWR(slug && currentWorkspace ? `WORKSPACE_PROJECTS_${slug}` : null, () => fetchProjects(slug), {
    revalidateIfStale: false,
    revalidateOnFocus: false,
  });
  // Read again when a project is created, archived, restored or joined.
  const counts = `${workspaceProjectIds?.length ?? 0}-${archivedProjectIds?.length ?? 0}-${joinedProjectIds.length}`;
  const { data, error, isLoading, mutate } = useSWR<TAtlanteProjectRow[], { status?: number }>(
    slug ? ["ATLANTE_PROJECTS_LIST", slug, counts] : null,
    () => projectService.getProjectsList(slug),
    { keepPreviousData: true, shouldRetryOnError: false }
  );
  const items: TProjectItem[] = [];
  for (const row of data ?? []) {
    const project = getProjectById(row.id);
    if (project) items.push({ project, row });
  }
  // A refused or failed request ends the waiting: the page says it in Italian (prova del pezzo 6).
  return {
    items,
    isLoading: !error && (isLoading || !data),
    failed: (!data && error ? (error.status === 403 ? "forbidden" : "other") : null) as "forbidden" | "other" | null,
    retry: () => void mutate(),
  };
}

function ViewButton(props: { on: boolean; label: string; icon: ReactNode; onClick: () => void; name: string }) {
  const { on, label, icon, onClick, name } = props;
  return (
    <Tooltip label={label}>
      <button
        type="button"
        aria-label={label}
        aria-pressed={on}
        onClick={onClick}
        className={cn(
          "grid size-7 place-items-center rounded-sm",
          on ? "bg-layer-1 text-primary shadow-raised-100" : "text-tertiary hover:text-primary"
        )}
        data-atlante={name}
      >
        {icon}
      </button>
    </Tooltip>
  );
}

/** "Filtri": the Account of the project and a person who works on it. */
const ProjectsFilters = observer(function ProjectsFilters({ items }: { items: TProjectItem[] }) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const options = projectsOptions;
  const people = (pick: (item: TProjectItem) => string[]) => {
    const ids = new Set<string>();
    for (const item of items) for (const id of pick(item)) ids.add(id);
    return sortBy(
      [...ids].map((id) => ({ id, name: personName(getUserDetails(id)) })).filter((one) => one.name),
      (one) => one.name.toLowerCase()
    );
  };
  const accounts = people((item) => (item.row.account ? [item.row.account] : []));
  const workers = people((item) => [...item.row.people, ...(item.row.account ? [item.row.account] : [])]);
  const on = !!options.account || !!options.worker;
  const list = (
    title: string,
    entries: { id: string; name: string }[],
    value: string | null,
    set: (id: string | null) => void
  ) => (
    <span className="flex flex-col gap-1">
      <span className="text-caption-sm-medium text-tertiary">{title}</span>
      <Checkbox label={t("atlante.projects.everybody")} checked={!value} onCheckedChange={() => set(null)} />
      {entries.map((entry) => (
        <Checkbox
          key={entry.id}
          label={entry.name}
          checked={value === entry.id}
          onCheckedChange={() => set(value === entry.id ? null : entry.id)}
        />
      ))}
    </span>
  );
  return (
    <Popover>
      <PopoverTrigger render={<button type="button" />}>
        <span
          className={cn(
            "flex h-7 items-center gap-1.5 rounded-md border px-2.5 text-body-xs-medium text-secondary",
            on ? "border-accent-strong text-accent-primary" : "border-subtle-1 hover:bg-layer-transparent-hover"
          )}
          data-atlante="projects-filters"
        >
          <FilterOutline width={14} height={14} />
          {t("atlante.projects.filters")}
        </span>
      </PopoverTrigger>
      <PopoverContent variant="rich" side="bottom" align="end">
        <PopoverBody>
          <div
            className="flex max-h-[60vh] w-[260px] flex-col gap-3 overflow-y-auto"
            data-atlante="projects-filters-menu"
          >
            {list(t("atlante.projects.account"), accounts, options.account, (id) => options.set("account", id))}
            {list(t("atlante.projects.person"), workers, options.worker, (id) => options.set("worker", id))}
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
});

/** "Visualizza": how to group the cards (none at the start) and the rows of the list (by client). */
const ProjectsDisplay = observer(function ProjectsDisplay() {
  const { t } = useTranslation();
  const options = projectsOptions;
  const key = options.view === "schede" ? "cardGroups" : "listGroups";
  return (
    <div className="flex w-[240px] flex-col gap-1.5 p-1" data-atlante="projects-display">
      <span className="text-caption-sm-medium text-tertiary">{t("atlante.projects.group_by")}</span>
      {GROUPS.map((group) => (
        <Checkbox
          key={group}
          label={t(`atlante.projects.groups.${group}`)}
          checked={options[key] === group}
          onCheckedChange={() => options.set(key, group)}
        />
      ))}
    </div>
  );
});

/** The bar of the page: "Progetti", the search, Schede and Elenco, Filtri, Visualizza and "Nuovo progetto". */
export const AtlanteProjectsHeader = observer(function AtlanteProjectsHeader() {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { toggleCreateProjectModal } = useCommandPalette();
  const { allowPermissions } = useUserPermissions();
  const { items } = useProjectItems();
  const [searching, setSearching] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  // On the phone the field opens with the magnifying glass and is ready to write.
  useEffect(() => {
    if (searching) field.current?.focus();
  }, [searching]);
  const options = projectsOptions;
  useEffect(() => {
    if (currentUser?.id) projectsOptions.load(currentUser.id);
  }, [currentUser?.id]);
  const canCreate = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.WORKSPACE
  );
  const search = (
    <label
      className={cn(
        "flex h-7 items-center gap-1.5 rounded-md border border-subtle-1 px-2 text-body-xs-regular text-primary",
        searching ? "flex w-full" : "hidden w-[200px] md:flex"
      )}
    >
      <SearchOutline width={14} height={14} className="shrink-0 text-tertiary" />
      <input
        value={options.search}
        onChange={(event) => options.setSearch(event.target.value)}
        placeholder={t("atlante.projects.search")}
        className="w-full bg-transparent outline-none placeholder:text-placeholder"
        data-atlante="projects-search"
        ref={field}
        onBlur={() => !options.search && setSearching(false)}
      />
    </label>
  );
  return (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={t("atlante.projects.title")}
                icon={<ProjectsOutline className="h-4 w-4 text-tertiary" />}
              />
            }
          />
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>
        <div className="flex items-center gap-2">
          {search}
          {!searching && (
            <button
              type="button"
              aria-label={t("atlante.projects.search")}
              className="grid size-7 place-items-center text-secondary md:hidden"
              onClick={() => setSearching(true)}
            >
              <SearchOutline width={18} height={18} />
            </button>
          )}
          <span
            className="hidden items-center gap-0.5 rounded-md bg-layer-2 p-0.5 md:flex"
            data-atlante="projects-views"
          >
            <ViewButton
              on={options.view === "schede"}
              label={t("atlante.projects.view_cards")}
              icon={<BoardLayoutOutline width={16} height={16} />}
              onClick={() => options.set("view", "schede")}
              name="projects-view-schede"
            />
            <ViewButton
              on={options.view === "elenco"}
              label={t("atlante.projects.view_list")}
              icon={<ListLayoutOutline width={16} height={16} />}
              onClick={() => options.set("view", "elenco")}
              name="projects-view-elenco"
            />
          </span>
          <span className="hidden md:flex">
            <ProjectsFilters items={items} />
          </span>
          <span className="hidden md:flex">
            <FiltersDropdown title={t("common.display")} placement="bottom-end">
              <ProjectsDisplay />
            </FiltersDropdown>
          </span>
          {canCreate && (
            <>
              <span className="hidden sm:flex">
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  icon={<AddOutline width={14} height={14} />}
                  label={t("atlante.projects.new")}
                  onClick={() => toggleCreateProjectModal(true)}
                />
              </span>
              <button
                type="button"
                aria-label={t("atlante.projects.new")}
                className="grid size-7 place-items-center text-secondary sm:hidden"
                onClick={() => toggleCreateProjectModal(true)}
              >
                <AddOutline width={18} height={18} />
              </button>
            </>
          )}
        </div>
      </Header.RightItem>
    </Header>
  );
});

function Chip(props: { on: boolean; children: ReactNode; name: string; menu?: boolean }) {
  const { on, children, name, menu } = props;
  return (
    <span
      className={cn(
        "flex h-7 items-center gap-1.5 rounded-md border px-2 text-body-xs-regular whitespace-nowrap md:px-2.5",
        on
          ? "border-accent-strong bg-accent-subtle font-medium text-accent-primary"
          : "border-subtle-1 text-secondary hover:bg-layer-transparent-hover"
      )}
      data-atlante={name}
      data-on={on}
    >
      {children}
      {menu && <ChevronDownOutline width={12} height={12} className="text-tertiary" />}
    </span>
  );
}

/** A quick filter with many choices: Cliente, Tipo di lavoro. */
const ManyChoice = observer(function ManyChoice(props: {
  label: string;
  shortLabel?: string;
  name: string;
  chosen: string[];
  entries: { value: string; label: string; mark?: ReactNode }[];
  onToggle: (value: string) => void;
  onClear: () => void;
  allLabel: string;
}) {
  const { label, shortLabel, name, chosen, entries, onToggle, onClear, allLabel } = props;
  const chosenLabels = entries.filter((entry) => chosen.includes(entry.value)).map((entry) => entry.label);
  const shown =
    chosenLabels.length === 1
      ? `${label}: ${chosenLabels[0]}`
      : chosenLabels.length
        ? `${label}: ${chosenLabels.length}`
        : label;
  return (
    <Popover>
      <PopoverTrigger render={<button type="button" />}>
        <Chip on={!!chosen.length} name={name} menu>
          <span className="hidden md:inline">{shown}</span>
          <span className="md:hidden">{chosen.length ? shown : (shortLabel ?? label)}</span>
        </Chip>
      </PopoverTrigger>
      <PopoverContent variant="rich" side="bottom" align="start">
        <PopoverBody>
          <div
            className="flex max-h-[60vh] w-[260px] max-w-[calc(100vw-32px)] flex-col gap-1 overflow-y-auto"
            data-atlante={`${name}-menu`}
          >
            <Checkbox label={allLabel} checked={!chosen.length} onCheckedChange={onClear} />
            <span className="my-1 border-t border-subtle" />
            {entries.map((entry) => (
              <span key={entry.value} className="flex items-center gap-2">
                {entry.mark}
                <Checkbox
                  label={entry.label}
                  checked={chosen.includes(entry.value)}
                  onCheckedChange={() => onToggle(entry.value)}
                />
              </span>
            ))}
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
});

function OneChoice<T extends string>(props: {
  label: string;
  value: T;
  items: T[];
  name: (value: T) => string;
  onChange: (value: T) => void;
  tag: string;
}) {
  const { label, value, items, name, onChange, tag } = props;
  return (
    <span className="flex items-center gap-2 text-caption-md-regular text-tertiary" data-atlante={tag}>
      {label}
      <Menu>
        <MenuTrigger render={<button type="button" />}>
          <Chip on={false} name={`${tag}-button`} menu>
            {name(value)}
          </Chip>
        </MenuTrigger>
        <MenuContent side="bottom" align="end">
          {items.map((item) => (
            <MenuItem key={item} label={name(item)} selected={item === value} onClick={() => onChange(item)} />
          ))}
        </MenuContent>
      </Menu>
    </span>
  );
}

/** The quick filters under the bar: "I miei progetti", Cliente, Tipo di lavoro, Archiviati; on the right the order
 * of the cards or the groups of the list. */
const QuickFilters = observer(function QuickFilters({ items, isAdmin }: { items: TProjectItem[]; isAdmin: boolean }) {
  const { t } = useTranslation();
  const options = projectsOptions;
  const clients = new Map<string, NonNullable<TProjectItem["row"]["client"]>>();
  const kinds = new Set<string>();
  for (const { row } of items) {
    if (row.client) clients.set(row.client.id, row.client);
    if (row.kind) kinds.add(row.kind);
  }
  const mine = mineIsOn(options, isAdmin);
  return (
    <div
      className="flex h-12 shrink-0 items-center gap-1.5 overflow-x-auto border-b border-subtle px-4 md:gap-2 md:px-6"
      data-atlante="projects-quick-filters"
    >
      <button type="button" onClick={() => options.set("mine", !mine)}>
        <Chip on={mine} name="projects-mine">
          {t("atlante.projects.mine")}
        </Chip>
      </button>
      <ManyChoice
        label={t("atlante.projects.client")}
        name="projects-clients"
        chosen={options.clients}
        allLabel={t("atlante.projects.all_clients")}
        entries={sortBy([...clients.values()], (client) => client.name.toLowerCase()).map((client) => ({
          value: client.id,
          label: client.name,
          mark: <AtlanteClientSymbol client={client} size={16} />,
        }))}
        onToggle={(value) => options.toggle("clients", value)}
        onClear={() => options.clear("clients")}
      />
      <ManyChoice
        label={t("atlante.projects.kind")}
        shortLabel={t("atlante.projects.kind_short")}
        name="projects-kinds"
        chosen={options.kinds}
        allLabel={t("atlante.projects.all_kinds")}
        entries={sortBy([...kinds]).map((kind) => ({ value: kind, label: kind }))}
        onToggle={(value) => options.toggle("kinds", value)}
        onClear={() => options.clear("kinds")}
      />
      <button type="button" onClick={() => options.set("archived", !options.archived)}>
        <Chip on={options.archived} name="projects-archived">
          {/* On the phone without the icon: the four quick filters stay in 390 px (prova del pezzo 6). */}
          <ArchiveOutline width={13} height={13} className="max-md:hidden" />
          {t("atlante.projects.archived_filter")}
        </Chip>
      </button>
      <span className="ml-auto hidden md:flex">
        {options.view === "schede" ? (
          <OneChoice<TProjectsSort>
            label={t("atlante.projects.sort_by")}
            value={CARD_SORTS.includes(options.sort) ? options.sort : "cliente"}
            items={CARD_SORTS}
            name={(value) => t(`atlante.projects.sorts.${value}`)}
            onChange={(value) => options.set("sort", value)}
            tag="projects-sort"
          />
        ) : (
          <OneChoice<TProjectsGroup>
            label={t("atlante.projects.group_by")}
            value={options.listGroups}
            items={GROUPS}
            name={(value) => t(`atlante.projects.groups.${value}`)}
            onChange={(value) => options.set("listGroups", value)}
            tag="projects-groups"
          />
        )}
      </span>
    </div>
  );
});

/** The title of a group of cards, when Visualizza groups them. */
function CardsGroupTitle({ group, kindGroups }: { group: TProjectsGroupOf; kindGroups: boolean }) {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-2 text-body-sm-semibold text-primary" data-atlante="projects-cards-group">
      {group.client ? (
        <>
          <AtlanteClientSymbol client={group.client} size={22} />
          <ClientCodeChip client={group.client} />
          {group.client.name}
        </>
      ) : kindGroups ? (
        (group.kind ?? t("atlante.projects.no_kind"))
      ) : (
        t("atlante.projects.no_client")
      )}
      <span className="text-body-xs-regular text-tertiary">
        {t("atlante.projects.count", { count: group.items.length })}
      </span>
    </span>
  );
}

/** The request was refused or failed: a message and "Riprova", never a waiting without end. */
function Failed(props: { why: "forbidden" | "other"; onRetry: () => void }) {
  const { t } = useTranslation();
  return (
    <div className="grid flex-1 place-items-center p-10 text-center" data-atlante="projects-failed" role="alert">
      <span className="flex max-w-[380px] flex-col items-center gap-2">
        <span className="text-body-sm-medium text-primary">{t("atlante.projects.failed_title")}</span>
        <span className="text-body-xs-regular text-tertiary">
          {t(props.why === "forbidden" ? "atlante.projects.failed_forbidden" : "atlante.projects.failed_hint")}
        </span>
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t("atlante.projects.retry")}
          onClick={props.onRetry}
        />
      </span>
    </div>
  );
}

function Empty() {
  const { t } = useTranslation();
  return (
    <div className="grid flex-1 place-items-center p-10 text-center" data-atlante="projects-empty">
      <span className="flex max-w-[360px] flex-col gap-1">
        <span className="text-body-sm-medium text-primary">{t("atlante.projects.empty_title")}</span>
        <span className="text-body-xs-regular text-tertiary">{t("atlante.projects.empty_hint")}</span>
      </span>
    </div>
  );
}

/** The page: the quick filters and the cards (on the phone always the cards, one per row, without the image) or the
 * list. */
export const AtlanteProjectsPage = observer(function AtlanteProjectsPage() {
  const { data: currentUser } = useUser();
  const { getUserDetails } = useMember();
  const isAdmin = useIsAdmin();
  const { items, isLoading, failed, retry } = useProjectItems();
  const options = projectsOptions;
  useEffect(() => {
    if (currentUser?.id) projectsOptions.load(currentUser.id);
  }, [currentUser?.id]);
  const names = (id: string) => personName(getUserDetails(id));
  const shown = sortProjects(filterProjects(items, options, isAdmin), options.sort, options.sortDown, names);
  const list = options.view === "elenco";
  const cardGroups = groupProjects(shown, options.cardGroups);
  const listGroups = groupProjects(shown, options.listGroups);
  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-surface-1" data-atlante="projects-page">
      <QuickFilters items={items} isAdmin={isAdmin} />
      {failed ? (
        <Failed why={failed} onRetry={retry} />
      ) : isLoading ? (
        <div className="grid grid-cols-1 gap-3.5 p-4 md:grid-cols-2 md:p-6 lg:grid-cols-3 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, index) => (
            // oxlint-disable-next-line react/no-array-index-key
            <span key={index} className="h-[260px] animate-pulse rounded-lg bg-layer-1" />
          ))}
        </div>
      ) : !shown.length ? (
        <Empty />
      ) : (
        <>
          {list && (
            <div className="hidden min-h-0 flex-1 flex-col md:flex">
              <AtlanteProjectsTable groups={listGroups} options={options} isAdmin={isAdmin} />
            </div>
          )}
          <div className={cn("min-h-0 flex-1 overflow-y-auto px-4 py-3 md:px-6 md:py-4", list && "md:hidden")}>
            <div className="flex flex-col gap-5">
              {cardGroups.map((group) => (
                <section key={group.key} className="flex flex-col gap-3">
                  {options.cardGroups !== "nessuno" && (
                    <CardsGroupTitle group={group} kindGroups={options.cardGroups === "tipo"} />
                  )}
                  <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2 md:gap-3.5 lg:grid-cols-3 xl:grid-cols-4">
                    {group.items.map(({ project, row }) => (
                      <AtlanteProjectCard key={project.id} project={project as TProject} row={row} isAdmin={isAdmin} />
                    ))}
                  </div>
                </section>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
});
