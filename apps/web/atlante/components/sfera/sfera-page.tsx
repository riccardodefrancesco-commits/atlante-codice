/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { isEmpty } from "lodash-es";
import { observer } from "mobx-react";
import { useParams, useSearchParams } from "next/navigation";
import useSWR from "swr";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { EIssueLayoutTypes, EIssuesStoreType } from "@plane/types";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { PreferencesOutline } from "@makeplane/propel/icons";
import { EUserPermissions, EUserPermissionsLevel, ISSUE_DISPLAY_FILTERS_BY_PAGE } from "@plane/constants";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { FiltersDropdown, LayoutSelection } from "@/components/issues/issue-layouts/filters";
import { IssuePeekOverview } from "@/components/issues/peek-overview";
import { WorkspaceLevelWorkItemFiltersHOC } from "@/components/work-item-filters/filters-hoc/workspace-level";
import { WorkItemFiltersRow } from "@/components/work-item-filters/filters-row";
import { FiltersToggle } from "@/components/rich-filters/filters-toggle";
import { useIssues } from "@/hooks/store/use-issues";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUser, useUserPermissions } from "@/hooks/store/user";
import { IssueService } from "@/services/issue";
import { useAppRouter } from "@/hooks/use-app-router";
import useSize from "@/hooks/use-window-size";
import { IssuesStoreContext } from "@/hooks/use-issue-layout-store";
import { AtlanteKanbanCard } from "@/atlante/components/board/kanban-card";
import { AtlanteSferaIcon } from "@/atlante/components/sfera-icon";
import { useAtlanteSferaAccess } from "@/atlante/hooks/use-sfera-access";
import { atlanteHomeService } from "@/atlante/services/home.service";
import { sferaOptions } from "@/atlante/sfera-options";
import type { TSferaGroups, TSferaOptions, TSferaRows, TSferaView } from "@/atlante/sfera-options";
import type { TAtlanteBoardIssue } from "@/atlante/types";
import { sferaCalendar } from "@/atlante/calendar-options";
import { AtlanteCalendarDisplayOptions } from "@/atlante/components/calendar/display-options";
import { AtlanteSferaCalendar } from "@/atlante/components/calendar/pages";
import { CalendarChoice } from "@/atlante/components/calendar/toolbar";
import { AtlanteMomentBoard } from "./board";
import { applyQuickFilters, onlyFollowedOf } from "@/atlante/sfera";
import { refreshSferaViews, useAtlanteSferaViews } from "@/atlante/hooks/use-sfera-views";
import { sferaViewWindows } from "@/atlante/sfera-view-windows";
import { ALL_WORK, copyOfView, phaseColumns, settingsOf, shownColumns, viewChanged } from "@/atlante/sfera-views";
import type { TAtlanteSferaView } from "@/atlante/types";
import { AtlanteViewNewTask } from "@/atlante/components/issue-modal/view-new-task";
import { AtlanteQuickFilters } from "./filters";
import { AtlanteSferaList } from "./list";
import { AtlantePhaseBoard } from "./phase-board";
import { useRowsOf } from "./rows";
import { AtlanteSferaTable, SortChoice } from "./table";
import { AtlanteSferaViewDialog, ColumnsChoice } from "./view-dialog";
import type { TViewDialog } from "./view-dialog";
import { AtlanteSferaViewChanged, AtlanteSferaViewMenu } from "./view-menu";

const VIEWS: Record<TSferaView, EIssueLayoutTypes> = {
  bacheca: EIssueLayoutTypes.KANBAN,
  elenco: EIssueLayoutTypes.LIST,
  calendario: EIssueLayoutTypes.CALENDAR,
  tabella: EIssueLayoutTypes.SPREADSHEET,
};
const ROWS: TSferaRows[] = ["cliente", "persona", "tipo", "progetto", "nessuna"];
const GROUPS: TSferaGroups[] = ["cliente", "persona", "tipo", "progetto", "momento"];
/** Plane's "Filtri" of the Sfera are the ones of its view "Tutte le task", which the Sfera takes the place of. */
const SFERA_VIEW = "all-issues";

type TSferaFilter = Parameters<typeof WorkItemFiltersRow>[0]["filter"];
const SferaFilterContext = createContext<TSferaFilter | undefined>(undefined);
type TFilters = Record<string, unknown>;
const issueService = new IssueService();

/** The address of the Sfera on a saved view, or on "Tutto il lavoro". */
const sferaAddress = (slug: string, viewId: string | null) => `/${slug}/sfera/${viewId ? `?vista=${viewId}` : ""}`;

/** The saved views of the Sfera (compito 03, pezzo 9), for the menu in the bar and for the page: the views the person
 * sees, the one on the screen and how one is opened. Opening a view puts its choices and its "Filtri" of Plane on the
 * screen; "Tutto il lavoro" comes back as the person left it. */
function useSferaViews() {
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const access = useAtlanteSferaAccess(slug);
  const views = useAtlanteSferaViews(slug, access === true);
  const filter = useContext(SferaFilterContext);
  const {
    issuesFilter: { getIssueFilters },
  } = useIssues(EIssuesStoreType.GLOBAL);
  const rich = getIssueFilters(SFERA_VIEW)?.richFilters as TFilters | undefined;
  const filters: TFilters = rich && !isEmpty(rich) ? rich : {};
  const current = views?.find((view) => view.id === sferaOptions.viewId) ?? null;
  const putFilters = (next: TFilters) => {
    if (!filter) return;
    filter.resetExpression(next as Parameters<typeof filter.resetExpression>[0], true);
    // The row of the chosen filters shows them, when the view has some.
    filter.toggleVisibility(!isEmpty(next));
  };
  const router = useAppRouter();
  const choose = (view: TAtlanteSferaView | null) => {
    if (view) {
      sferaOptions.openView(view.id, view.settings, filters);
      putFilters(view.filters);
    } else if (sferaOptions.viewId !== null) putFilters(sferaOptions.backToAllWork());
    // The address says which view is on the screen: it can be copied and sent to who sees the Sfera.
    router.replace(sferaAddress(slug, view?.id ?? null));
  };
  return { slug, views, current, filters, choose, putFilters };
}

/** The menu of the views in the bar, next to the title. */
const SferaViewMenuInBar = observer(function SferaViewMenuInBar({ phone }: { phone: boolean }) {
  const { views, current, choose } = useSferaViews();
  if (!views) return null;
  return <AtlanteSferaViewMenu views={views} current={current} onChoose={choose} onlyChoose={phone} />;
});

/** Plane's "Filtri" of the Sfera, as its view "Tutte le task" keeps them: prepared around the bar and the page, so
 * that the button in the bar and the row of the chosen filters in the page use the same filter. */
export const AtlanteSferaFilters = observer(function AtlanteSferaFilters({ children }: { children: ReactNode }) {
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const {
    issuesFilter: { fetchFilters, getIssueFilters, updateFilterExpression },
  } = useIssues(EIssuesStoreType.GLOBAL);
  const { isLoading } = useSWR(slug ? ["ATLANTE_SFERA_FILTERS", slug] : null, () => fetchFilters(slug, SFERA_VIEW), {
    revalidateIfStale: false,
    revalidateOnFocus: false,
  });
  const saved = getIssueFilters(SFERA_VIEW);
  // The filters the person chose last time come first: the button and the row start from them.
  if (isLoading) return null;
  return (
    <IssuesStoreContext.Provider value={EIssuesStoreType.GLOBAL}>
      <WorkspaceLevelWorkItemFiltersHOC
        entityId={SFERA_VIEW}
        entityType={EIssuesStoreType.GLOBAL}
        filtersToShowByLayout={ISSUE_DISPLAY_FILTERS_BY_PAGE.my_issues.filters}
        // As Plane's view "Tutte le task": always the filters, empty until the person chooses some.
        initialWorkItemFilters={{
          displayFilters: saved?.displayFilters,
          displayProperties: saved?.displayProperties,
          kanbanFilters: saved?.kanbanFilters,
          richFilters: saved?.richFilters ?? {},
        }}
        updateFilters={updateFilterExpression.bind(updateFilterExpression, slug, SFERA_VIEW)}
        workspaceSlug={slug}
      >
        {({ filter }) => <SferaFilterContext.Provider value={filter}>{children}</SferaFilterContext.Provider>}
      </WorkspaceLevelWorkItemFiltersHOC>
    </IssuesStoreContext.Provider>
  );
});

/** "Filtri" in the bar, as Plane's: the same button and the same filter as the row under it. */
const SferaFiltersButton = observer(function SferaFiltersButton() {
  const filter = useContext(SferaFilterContext);
  if (!filter) return null;
  return (
    <span className="flex" data-atlante="sfera-filtri">
      <FiltersToggle filter={filter} />
    </span>
  );
});

/** "Visualizza" of the Sfera: as the others of Atlante, the done ones (the column Fatto of the Board, the tasks closed
 * this month in the List and the Table); in the Calendar the choices of the calendar. */
const AtlanteSferaDisplay = observer(function AtlanteSferaDisplay() {
  const { t } = useTranslation();
  const options = sferaOptions;
  if (options.view === "calendario")
    return (
      <AtlanteCalendarDisplayOptions
        options={sferaCalendar}
        items={["cliente", "fase", "urgente", "codice", "progetto"]}
        doneHint={t("atlante.calendar.display.done_project")}
      />
    );
  const board = options.view === "bacheca";
  return (
    <div className="flex w-[276px] flex-col gap-2.5 p-1" data-atlante="sfera-display">
      <span className="flex flex-col gap-0.5">
        <Checkbox
          label={t("atlante.calendar.display.show_done")}
          checked={board ? options.showDoneColumn : options.showDoneRows}
          onCheckedChange={(value) => options.set(board ? "showDoneColumn" : "showDoneRows", value === true)}
        />
        <span className="pl-6 text-caption-sm-regular text-tertiary">
          {board ? t("atlante.sfera.display.done_column") : t("atlante.sfera.display.done_rows")}
        </span>
      </span>
      <span className="border-t border-subtle" />
      <span className="text-caption-sm-regular text-tertiary">{t("atlante.calendar.display.only_you")}</span>
    </div>
  );
});

/** The bar of the Sfera: its icon and name, the four views as Plane's (Bacheca, Elenco, Calendario, Tabella). */
export const AtlanteSferaHeader = observer(function AtlanteSferaHeader() {
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const [width] = useSize();
  useEffect(() => {
    if (currentUser?.id) sferaOptions.load(currentUser.id);
  }, [currentUser?.id]);
  return (
    <Header>
      <Header.LeftItem>
        <Breadcrumbs>
          <Breadcrumbs.Item
            component={
              <BreadcrumbLink
                label={t("atlante.sfera.title")}
                icon={<AtlanteSferaIcon className="h-4 w-4 text-tertiary" />}
              />
            }
          />
          {/* The view on the screen ("Tutto il lavoro" at the start) with its menu (pezzo 9). */}
          <Breadcrumbs.Item component={<SferaViewMenuInBar phone={!!width && width < 768} />} />
        </Breadcrumbs>
      </Header.LeftItem>
      <Header.RightItem>
        <div className="flex items-center gap-2">
          {/* On the phone the Sfera is always a list: no choice of the view. */}
          <span className="hidden md:flex">
            <LayoutSelection
              layouts={Object.values(VIEWS)}
              selectedLayout={VIEWS[sferaOptions.view]}
              onChange={(layout) => {
                const view = (Object.keys(VIEWS) as TSferaView[]).find((key) => VIEWS[key] === layout);
                if (view) sferaOptions.set("view", view);
              }}
            />
          </span>
          <SferaFiltersButton />
          {/* On a narrow screen only the icon, as in the pages of the projects: the bar keeps its margin (prova del
              pezzo 9, segnalazione 7). */}
          <FiltersDropdown
            miniIcon={<PreferencesOutline className="size-3.5" />}
            title={t("common.display")}
            placement="bottom-end"
          >
            <AtlanteSferaDisplay />
          </FiltersDropdown>
        </div>
      </Header.RightItem>
    </Header>
  );
});

/** "Righe per" / "Raggruppa per": a label and the choice, on the left under the bar. */
export function RowsChoice<T extends string>(props: {
  label: string;
  value: T;
  items: T[];
  onChange: (value: T) => void;
  name: (value: T) => string;
}) {
  const { label, value, items, onChange, name } = props;
  return (
    <span className="flex items-center gap-2 text-caption-md-regular text-tertiary" data-atlante="sfera-rows">
      {label}
      <CalendarChoice
        name="sfera-rows-choice"
        label={name(value)}
        value={value}
        items={items.map((item) => ({ value: item, label: name(item) }))}
        onChange={onChange}
      />
    </span>
  );
}

/** The quick filters but Clienti: the numbers next to the clients count what the other filters leave. */
const withoutClients = (options: TSferaOptions) =>
  ({
    executor: options.executor,
    clients: [],
    workType: options.workType,
    delivery: options.delivery,
  }) as unknown as TSferaOptions;

/** The Sfera di cristallo (screens 7 and 8, regole_sfera.py): the work of everybody. Only for who is admin or project
 * manager: the others go back to the Home. With the saved views and the Board by phase (pezzo 9,
 * docs/proposta-bacheca-di-reparto.md). */
export const AtlanteSferaPage = observer(function AtlanteSferaPage() {
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { t } = useTranslation();
  const router = useAppRouter();
  const searchParams = useSearchParams();
  const access = useAtlanteSferaAccess(slug);
  const { setPeekIssue, peekIssue, fetchIssue, issue: issueStore } = useIssueDetail();
  const { fetchWorkspaceStates } = useProjectState();
  const { allowPermissions } = useUserPermissions();
  const rowsOf = useRowsOf();
  const [width] = useSize();
  const { views, current, filters: richFilters, choose, putFilters } = useSferaViews();
  // Arrived from the Home on "Tutto il lavoro" (#104): its "Filtri" come back, once.
  useEffect(() => {
    const filtersToPut = sferaOptions.takeFiltersToPut();
    if (filtersToPut) putFilters(filtersToPut as TFilters);
    // oxlint-disable-next-line eslint-plugin-react-hooks/exhaustive-deps -- once, when the Sfera opens
  }, []);
  const [savingView, setSavingView] = useState(false);
  const [deletingView, setDeletingView] = useState(false);
  useEffect(() => {
    if (access === false) router.replace(`/${slug}/`);
  }, [access, router, slug]);
  useSWR(access ? ["ATLANTE_SFERA_STATES", slug] : null, () => fetchWorkspaceStates(slug));
  // Plane's "Filtri" (phase, urgency, project, labels, dates...), prepared by AtlanteSferaFilters.
  const sferaFilter = useContext(SferaFilterContext);
  // After "Pulisci tutto", or when its last filter goes, the row of the chosen filters closes: no empty bar.
  const conditions = sferaFilter?.allConditionsForDisplay.length ?? 0;
  const conditionsBefore = useRef(conditions);
  useEffect(() => {
    if (sferaFilter && conditionsBefore.current > 0 && conditions === 0) sferaFilter.toggleVisibility(false);
    conditionsBefore.current = conditions;
  }, [sferaFilter, conditions]);
  const filters = isEmpty(richFilters) ? undefined : JSON.stringify(richFilters);
  const { data, mutate: mutateSfera } = useSWR(
    access ? ["ATLANTE_SFERA", slug, filters] : null,
    () => atlanteHomeService.getSfera(slug, filters),
    { keepPreviousData: true }
  );
  // The sheet of a task closes: what was done there (the editor chosen, another phase) is on the board at once.
  const peeked = !!peekIssue;
  const peekedBefore = useRef(peeked);
  useEffect(() => {
    if (peekedBefore.current && !peeked) void mutateSfera();
    peekedBefore.current = peeked;
  }, [peeked, mutateSfera]);
  // A view opened by its address (?vista=): only among the views the person sees. Once per address.
  const linked = searchParams.get("vista");
  const linkedDone = useRef<string | null>(null);
  useEffect(() => {
    if (!views || !linked || linkedDone.current === linked) return;
    linkedDone.current = linked;
    const view = views.find((one) => one.id === linked);
    if (view && view.id !== sferaOptions.viewId) choose(view);
    // A view that is not there, or that the person does not see: the address goes back to what is on the screen.
    if (!view) router.replace(sferaAddress(slug, current?.id ?? null));
    // oxlint-disable-next-line eslint-plugin-react-hooks/exhaustive-deps -- once for each address, when the views arrive
  }, [views, linked]);
  // Opened without a view in the address, on the view the person was looking at last time: the address says so.
  const unlinked = !linked && current ? current.id : null;
  useEffect(() => {
    if (unlinked) router.replace(sferaAddress(slug, unlinked));
  }, [unlinked, router, slug]);
  // The view on the screen was taken away, or is no longer shown to the person: back to "Tutto il lavoro".
  const gone = !!views && sferaOptions.viewId !== null && !current;
  useEffect(() => {
    if (!gone) return;
    choose(null);
    setToast({ type: "info", title: t("atlante.sfera.views.gone") });
    // oxlint-disable-next-line eslint-plugin-react-hooks/exhaustive-deps -- only when the view goes
  }, [gone]);
  // "Nuova task" at the top, while the Sfera is on the screen, makes a task from the view the person is looking at.
  const screenName = current?.name ?? t("atlante.sfera.title");
  const screenType = sferaOptions.workType;
  const screenClient = sferaOptions.clients.length === 1 ? sferaOptions.clients[0] : null;
  useEffect(() => {
    if (!access) return;
    sferaViewWindows.setScreen({ viewName: screenName, workType: screenType, clientId: screenClient });
    return () => sferaViewWindows.setScreen(null);
  }, [access, screenName, screenType, screenClient]);
  if (!data) return null;

  const options = sferaOptions;
  // On the phone the Sfera opens as a list: five columns do not fit a narrow screen.
  const phone = !!width && width < 768;
  const view: TSferaView = phone ? "elenco" : options.view;
  const onlyFollowed = onlyFollowedOf(options, data.admin);
  const issues = applyQuickFilters(data.issues, options, {
    today: data.today,
    followed: data.followed_project_ids,
    onlyFollowed,
    delivery: view !== "calendario",
  });
  const open = (issue: TAtlanteBoardIssue) =>
    setPeekIssue({ workspaceSlug: slug, projectId: issue.project_id ?? "", issueId: issue.id });
  // The List and the Table show the work going on; the tasks closed this month only with "Mostra le fatte".
  const going = options.showDoneRows ? issues : issues.filter((issue) => issue.atlante_moment !== "fatto");
  // The Board by phase (pezzo 9): with one kind of work the columns can be the real phases.
  const byPhase = view === "bacheca" && shownColumns(options.columns, options.workType) === "fasi";
  const settingsNow = settingsOf(options);
  const changed = !!current && viewChanged(current, settingsNow, richFilters);

  /** A card left on another phase: the task takes the state of that phase in its own project. The card moves at
   * once; then the server says who has it now and its delivery (the rules of the phase), and the board follows. */
  const saveState = async (issue: TAtlanteBoardIssue, stateId: string) => {
    const projectId = issue.project_id ?? "";
    const phase = Object.entries(data.phase_states?.[projectId] ?? {}).find(([, id]) => id === stateId)?.[0];
    await mutateSfera(
      (now) =>
        now && {
          ...now,
          issues: now.issues.map((one) =>
            one.id === issue.id ? { ...one, state_id: stateId, atlante_phase: phase ?? one.atlante_phase } : one
          ),
        },
      { revalidate: false }
    );
    try {
      await issueService.patchIssue(slug, projectId, issue.id, { state_id: stateId });
    } catch (error) {
      await mutateSfera();
      setToast({
        type: "error",
        title: t("atlante.sfera.views.move_error"),
        message: (error as { error?: string } | undefined)?.error ?? t("atlante.sfera.views.retry"),
      });
      throw error;
    }
    await mutateSfera();
    // The sheet of the same task, if it is open or was opened before, reads it again.
    if (issueStore.getIssueById(issue.id)) void fetchIssue(slug, projectId, issue.id);
  };
  const canMove = (projectId: string | null | undefined) =>
    !!projectId &&
    allowPermissions([EUserPermissions.ADMIN, EUserPermissions.MEMBER], EUserPermissionsLevel.PROJECT, slug, projectId);

  /** "Salva" of the bar "Hai cambiato <vista>": the view takes what is on the screen. */
  const saveView = async () => {
    if (!current || savingView) return;
    setSavingView(true);
    try {
      const saved = await atlanteHomeService.updateSferaView(slug, current.id, {
        settings: { ...settingsNow, layout: current.settings.layout },
        filters: richFilters,
      });
      await refreshSferaViews(slug, (list) => list.map((one) => (one.id === saved.id ? saved : one)));
      setToast({ type: "success", title: t("atlante.sfera.views.saved", { name: saved.name }) });
    } catch (error) {
      setToast({
        type: "error",
        title: t("atlante.sfera.views.error"),
        message: (error as { error?: string } | undefined)?.error ?? t("atlante.sfera.views.retry"),
      });
    } finally {
      setSavingView(false);
    }
  };

  // The windows the menu of the views asks for.
  const asked = sferaViewWindows.dialog;
  let dialog: TViewDialog | null = null;
  if (asked?.mode === "new") dialog = { mode: "new", name: "", access: "io", settings: ALL_WORK, filters: {} };
  else if (asked?.mode === "screen")
    dialog = { mode: "screen", name: "", access: "io", settings: settingsNow, filters: richFilters };
  else if (asked?.view && asked.mode === "edit")
    dialog = {
      mode: "edit",
      name: asked.view.name,
      access: asked.view.access,
      settings: asked.view.settings,
      filters: asked.view.filters,
      view: asked.view,
    };
  else if (asked?.view && asked.mode === "copy")
    // "Duplica": a new view with the same choices, of who duplicates it, from "Solo io".
    dialog = copyOfView(
      asked.view,
      (views ?? []).map((one) => one.name)
    );
  const toDelete = sferaViewWindows.deleting;

  let left: ReactNode = null;
  let body: ReactNode = null;
  if (view === "bacheca") {
    left = (
      <span className="flex flex-wrap items-center gap-4">
        <RowsChoice
          label={t("atlante.sfera.rows_by")}
          value={options.rows}
          items={ROWS}
          onChange={(value) => options.set("rows", value)}
          name={(value) => t(`atlante.sfera.rows.${value}`)}
        />
        {/* With one kind of work: "Colonne: Momenti | Fasi" (check 7). */}
        {options.workType && (
          <ColumnsChoice
            value={shownColumns(options.columns, options.workType)}
            onChange={(value) => options.set("columns", value)}
          />
        )}
      </span>
    );
    const shown = options.showDoneColumn ? issues : issues.filter((issue) => issue.atlante_moment !== "fatto");
    body = byPhase ? (
      <AtlantePhaseBoard
        // Another kind of work has other phases: the bar of the closed ones starts again.
        key={options.workType}
        options={options}
        rows={rowsOf(shown, options.rows, data.today)}
        plain={options.rows === "nessuna"}
        width={206}
        columns={phaseColumns(data.phases, options.workType).filter(
          (column) => options.showDoneColumn || column.group !== "completed"
        )}
        states={data.phase_states}
        onOpen={open}
        saveState={saveState}
        canMove={canMove}
        onAdd={(column) => sferaViewWindows.addTask(column)}
        today={data.today}
        // The column is already the phase: the card does not repeat it.
        renderCard={(issue) => <AtlanteKanbanCard issue={issue} updateIssue={undefined} isReadOnly />}
      />
    ) : (
      <AtlanteMomentBoard
        options={options}
        rows={rowsOf(shown, options.rows, data.today)}
        plain={options.rows === "nessuna"}
        width={206}
        onOpen={open}
        renderCard={(issue) => <AtlanteKanbanCard issue={issue} updateIssue={undefined} isReadOnly showPhase />}
      />
    );
  } else if (view === "elenco") {
    // On the phone a view that opens as a Board keeps its rows as the groups of the list.
    const groups = phone && options.view === "bacheca" && options.rows !== "nessuna" ? options.rows : options.groups;
    left = phone ? null : (
      <RowsChoice
        label={t("atlante.sfera.group_by")}
        value={options.groups}
        items={GROUPS}
        onChange={(value) => options.set("groups", value)}
        name={(value) => t(`atlante.sfera.rows.${value}`)}
      />
    );
    body = (
      <AtlanteSferaList
        rows={rowsOf(going, groups, data.today)}
        options={options}
        today={data.today}
        onOpen={open}
        compact={phone}
      />
    );
  } else if (view === "tabella") {
    left = <SortChoice options={options} />;
    body = <AtlanteSferaTable issues={going} options={options} today={data.today} onOpen={open} />;
  } else {
    body = (
      <AtlanteSferaCalendar
        workspaceSlug={slug}
        planeFilters={filters}
        filters={options}
        followed={data.followed_project_ids}
        onlyFollowed={onlyFollowed}
      />
    );
  }

  return (
    <IssuesStoreContext.Provider value={EIssuesStoreType.GLOBAL}>
      <div className="flex h-full w-full flex-col overflow-hidden" data-atlante="sfera">
        {current && changed && !phone && (
          <AtlanteSferaViewChanged
            view={current}
            saving={savingView}
            onSave={() => void saveView()}
            onUndo={() => choose(current)}
          />
        )}
        {sferaFilter && <WorkItemFiltersRow filter={sferaFilter} />}
        {view !== "calendario" && (
          <div className={cn("flex flex-wrap items-center justify-between gap-3 pt-4 pb-3", phone ? "px-4" : "px-6")}>
            {left ?? <span />}
            <AtlanteQuickFilters
              options={options}
              issues={data.issues}
              counting={applyQuickFilters(data.issues, withoutClients(options), {
                today: data.today,
                followed: data.followed_project_ids,
                onlyFollowed,
              })}
              onlyFollowed={onlyFollowed}
              noneFollowed={onlyFollowed && !data.followed_project_ids.length}
            />
          </div>
        )}
        {onlyFollowed && !data.followed_project_ids.length && (
          <p
            className={cn("pb-3 text-body-sm-regular text-tertiary", phone ? "px-4" : "px-6", {
              "pt-3": view === "calendario",
            })}
            data-atlante="sfera-none-followed-hint"
          >
            {t("atlante.sfera.filters.none_followed_hint")}
          </p>
        )}
        <div className={cn("flex-1 overflow-auto", view === "calendario" ? "" : phone ? "px-4 pb-10" : "px-6 pb-10")}>
          {body}
        </div>
      </div>
      <IssuePeekOverview />
      {dialog && (
        <AtlanteSferaViewDialog
          // A new window for every request: its choices start from what was asked.
          key={`${asked?.mode}-${asked?.view?.id ?? ""}`}
          {...dialog}
          workspaceSlug={slug}
          views={views ?? []}
          issues={data.issues}
          onClose={() => sferaViewWindows.close()}
          onSaved={(saved, how) => {
            sferaViewWindows.close();
            void refreshSferaViews(slug, (list) =>
              list.some((one) => one.id === saved.id)
                ? list.map((one) => (one.id === saved.id ? saved : one))
                : [...list, saved]
            );
            // A new view is the one on the screen from now on; a changed one too, if it was.
            if (how === "created" || saved.id === options.viewId) choose(saved);
            setToast({
              type: "success",
              title: t(how === "created" ? "atlante.sfera.views.created" : "atlante.sfera.views.saved", {
                name: saved.name,
              }),
            });
          }}
        />
      )}
      {toDelete && (
        <ConfirmDialog
          isOpen
          handleClose={() => sferaViewWindows.close()}
          handleSubmit={async () => {
            setDeletingView(true);
            try {
              await atlanteHomeService.deleteSferaView(slug, toDelete.id);
              if (options.viewId === toDelete.id) choose(null);
              await refreshSferaViews(slug, (list) => list.filter((one) => one.id !== toDelete.id));
              setToast({ type: "success", title: t("atlante.sfera.views.deleted", { name: toDelete.name }) });
            } catch (error) {
              setToast({
                type: "error",
                title: t("atlante.sfera.views.delete_error"),
                message: (error as { error?: string } | undefined)?.error ?? t("atlante.sfera.views.retry"),
              });
            } finally {
              setDeletingView(false);
              sferaViewWindows.close();
            }
          }}
          isSubmitting={deletingView}
          variant="danger"
          title={t("atlante.sfera.views.delete_title", { name: toDelete.name })}
          content={t("atlante.sfera.views.delete_text")}
          primaryButtonText={{
            default: t("atlante.sfera.views.delete_confirm"),
            loading: t("atlante.sfera.views.delete_doing"),
          }}
          secondaryButtonText={t("atlante.sfera.views.delete_keep")}
        />
      )}
      {sferaViewWindows.newTask && (
        <AtlanteViewNewTask
          workspaceSlug={slug}
          viewName={screenName}
          workType={screenType}
          clientId={screenClient}
          column={sferaViewWindows.newTask.column}
          onClose={() => sferaViewWindows.close()}
          onCreated={() => void mutateSfera()}
        />
      )}
    </IssuesStoreContext.Provider>
  );
});
