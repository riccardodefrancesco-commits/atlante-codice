/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactElement, ReactNode } from "react";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { dropTargetForElements, monitorForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Popover, PopoverContent } from "@makeplane/propel/components/popover";
import { Tooltip, TooltipProvider } from "@makeplane/propel/components/tooltip";
import { CloseOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { EIssuesStoreType, IIssueMap, TIssue, TIssueGroupByOptions } from "@plane/types";
import { cn } from "@plane/utils";
import type { GroupDropLocation } from "@/components/issues/issue-layouts/utils";
import {
  getDestinationFromDropPayload,
  getGroupByColumns,
  getIssueBlockId,
  getSourceFromDropPayload,
  highlightIssueOnDrop,
  isWorkspaceLevel,
} from "@/components/issues/issue-layouts/utils";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import useIssuePeekOverviewRedirection from "@/hooks/use-issue-peek-overview-redirection";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { AtlanteKanbanCard } from "@/atlante/components/board/kanban-card";
import { CLOSING, NOTICE_AFTER_FLIGHT, closeTask, closesTask, greetInColumn } from "@/atlante/closing";
import { PHASE_RECEIVED } from "@/atlante/duplicate";
import type { TClosedPhasesState } from "@/atlante/closed-phases";
import {
  CURVES,
  MOTION,
  closedByHand,
  closedPhases,
  dragBarWidth,
  dragPanelPlace,
  emptyPhases,
  isClosed,
  previewWidth,
  reducedMotion,
} from "@/atlante/closed-phases";

/** A phase of the board as the bar needs it: Plane's group of the state, its icon and its number of tasks.
 * `group` is Plane's group of the state: "completed" is Fatto, where leaving a card closes the task (pezzo 7). */
export type TBoardPhase = { id: string; name: string; icon: ReactNode; count: number | undefined; group?: string };

type TToggle = (toggle: "group_by" | "sub_group_by", value: string) => void;

const NONE: ReadonlySet<string> = new Set();
const PREVIEW_CARDS = 3;
const { out: EASE_OUT, in: EASE_IN, standard: EASE_STANDARD } = CURVES;

const animate = (element: Element | null | undefined, keyframes: Keyframe[], duration: number, easing: string) =>
  reducedMotion() || !element ? undefined : element.animate(keyframes, { duration, easing });

/** The state of the closed phases of one board: which phases are squares, and the movements in progress. */
export function useAtlanteClosedPhases({
  enabled,
  loading,
  phases,
  collapsed,
  toggleCollapsed,
}: {
  enabled: boolean;
  /** The board is loading its tasks: what is empty is counted again when it has loaded. */
  loading: boolean;
  phases: TBoardPhase[];
  collapsed: string[];
  toggleCollapsed: TToggle;
}) {
  // The phases empty when the board loads: one that empties while people work stays a column until next time.
  // Worked out while rendering, as React suggests for a value that follows the props.
  const [emptyAtLoad, setEmptyAtLoad] = useState(() => (enabled && !loading ? emptyPhases(phases) : undefined));
  const [opened, setOpened] = useState<ReadonlySet<string>>(NONE);
  if ((loading || !enabled) && emptyAtLoad) {
    setEmptyAtLoad(undefined);
    setOpened(NONE);
  } else if (enabled && !loading && !emptyAtLoad) {
    const empty = emptyPhases(phases);
    if (empty) setEmptyAtLoad(empty);
  }
  const [closing, setClosing] = useState<string | null>(null);
  const [opening, setOpening] = useState<string | null>(null);
  const [arrived, setArrived] = useState<string | null>(null);
  const [leaving, setLeaving] = useState<string | null>(null);
  const [bumped, setBumped] = useState<string | null>(null);
  const [green, setGreen] = useState<string | null>(null);
  const ready = enabled && !!emptyAtLoad;
  const state: TClosedPhasesState = { collapsed, emptyAtLoad: emptyAtLoad ?? NONE, opened };
  const later = (fn: () => void, ms: number) => window.setTimeout(fn, reducedMotion() ? 0 : ms);

  /** "Apri nella bacheca": the column widens at its place in the path, the square leaves the bar. */
  const open = (id: string) => {
    setLeaving(id);
    later(() => setLeaving(null), MOTION.squareInOut);
    if (collapsed.includes(id)) toggleCollapsed("group_by", id);
    setOpened((before) => new Set(before).add(id));
    setOpening(id);
    later(() => {
      setOpening(null);
      revealColumn(id);
    }, MOTION.columnOpen + 10);
  };

  /** Plane's "comprimi" of a column: it narrows, then its square enters the bar with a halo. */
  const toggle: TToggle = (which, id) => {
    if (!ready || which !== "group_by") return toggleCollapsed(which, id);
    if (collapsed.includes(id)) return open(id);
    setClosing(id);
    later(() => {
      toggleCollapsed("group_by", id);
      setClosing(null);
      setArrived(id);
      later(() => setArrived(null), MOTION.halo + 100);
    }, MOTION.columnClose);
  };

  /** A card arrived in a closed phase: closed because empty it opens again, closed by hand it stays closed. A task
   * closed in Fatto: the square also stays green for 600 ms (pezzo 7). */
  const received = (id: string, closed = false) => {
    if (closedByHand(id, state)) {
      setBumped(id);
      later(() => setBumped(null), 220);
      if (closed) {
        setGreen(id);
        later(() => setGreen(null), CLOSING.squareGreen);
      }
      return true;
    }
    open(id);
    return false;
  };

  // A card born in a phase without being dragged there (a copy made with "Duplica", pezzo 8): if that phase is
  // closed in the bar its number goes up with the bounce, or it opens when it was closed only because empty.
  const onBorn = useRef<(id: string) => void>(() => undefined);
  onBorn.current = (id: string) => {
    if (ready && closedPhases(phases, state).some((phase) => phase.id === id)) received(id);
  };
  useEffect(() => {
    const listen = (event: Event) => {
      const stateId = (event as CustomEvent<{ stateId?: string }>).detail?.stateId;
      if (stateId) onBorn.current(stateId);
    };
    window.addEventListener(PHASE_RECEIVED, listen);
    return () => window.removeEventListener(PHASE_RECEIVED, listen);
  }, []);

  const squares = ready
    ? closedPhases(phases, state).filter((phase) => phase.id !== closing || collapsed.includes(phase.id))
    : [];
  return {
    enabled: ready,
    phases,
    state,
    squares: phases.filter(
      (phase) => squares.some((square) => square.id === phase.id) || (phase.id === leaving && ready)
    ),
    arrived,
    leaving,
    bumped,
    green,
    /** For Plane's board: the phase is a square, not a column. */
    isClosedColumn: (id: string) => ready && id !== closing && isClosed(id, state),
    /** For Plane's board: the movement of a column that opens or closes. */
    columnClass: (id: string) =>
      id === closing ? "atlante-column-close" : id === opening ? "atlante-column-open" : "",
    toggle,
    open,
    received,
  };
}

export type TAtlanteClosedPhases = ReturnType<typeof useAtlanteClosedPhases>;

/** For Plane's board root: the phases of the board grouped by state, with their numbers of tasks. The bar is
 * only for the board grouped by phase, without sub-groups (the swimlanes keep Plane's columns). */
export function useAtlanteBoardPhases({
  groupBy,
  subGroupBy,
  isEpic,
  storeType,
  getGroupIssueCount,
  loading,
  collapsed,
  toggleCollapsed,
}: {
  groupBy: TIssueGroupByOptions | undefined;
  subGroupBy: TIssueGroupByOptions | undefined;
  isEpic: boolean;
  storeType: EIssuesStoreType;
  getGroupIssueCount: (
    groupId: string | undefined,
    subGroupId: string | undefined,
    cumulative: boolean
  ) => number | undefined;
  loading: boolean;
  collapsed: string[];
  toggleCollapsed: TToggle;
}) {
  const enabled = groupBy === "state" && !subGroupBy && !isEpic;
  const { getStateById } = useProjectState();
  const columns = enabled
    ? (getGroupByColumns({
        groupBy: "state",
        includeNone: true,
        isWorkspaceLevel: isWorkspaceLevel(storeType),
        isEpic,
      }) ?? [])
    : [];
  return useAtlanteClosedPhases({
    enabled,
    loading,
    phases: columns.map((column) => ({
      id: column.id,
      name: column.name,
      icon: column.icon,
      count: getGroupIssueCount(column.id, undefined, false),
      group: getStateById(column.id)?.group,
    })),
    collapsed,
    toggleCollapsed,
  });
}

const ClosedPhasesContext = createContext<TAtlanteClosedPhases | null>(null);
export const AtlanteClosedPhasesProvider = ClosedPhasesContext.Provider;

/** For Plane's board columns: which phases are squares in the bar and how a column moves. */
export const useAtlanteClosedColumns = () => useContext(ClosedPhasesContext);

/** On Plane's "comprimi" of a column, Plane's hint on two lines: the column goes into the bar on the left. */
export function AtlanteCollapseHint({ children }: { children: ReactElement }) {
  const { t } = useTranslation();
  const closed = useAtlanteClosedColumns();
  if (!closed?.enabled) return children;
  return (
    <Tooltip
      label={t("atlante.closed_phases.collapse")}
      shortcut={t("atlante.closed_phases.collapse_hint")}
      layout="stacked"
    >
      {children}
    </Tooltip>
  );
}

/** If the column that opened ends up outside the screen, the board scrolls to show it. */
function revealColumn(id: string) {
  const column = document.querySelector(`[data-atlante-column="${CSS.escape(id)}"]`);
  if (!column) return;
  column.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", inline: "nearest", block: "nearest" });
  animate(
    column.firstElementChild,
    [{ backgroundColor: "var(--background-color-accent-subtle)" }, { backgroundColor: "transparent" }],
    600,
    "ease"
  );
}

type TBarProps = {
  phases: TAtlanteClosedPhases;
  issuesMap: IIssueMap;
  issueIdsOf: (groupId: string) => string[];
  /** Without it the cards are not dragged onto the bar (the Sfera and the Board of Il tuo lavoro). */
  handleOnDrop?: (source: GroupDropLocation, destination: GroupDropLocation) => Promise<void>;
  updateIssue: ((projectId: string | null, issueId: string, data: Partial<TIssue>) => Promise<void>) | undefined;
  loadMoreIssues: (groupId?: string, subGroupId?: string) => void;
  isEpic?: boolean;
  /** Where the bar stands, if not on the left of Plane's board. */
  className?: string;
  /** The preview of a phase without tasks, if not "Trascina qui una card". */
  emptyText?: string;
  /** Where the phases of the bar are not states of one project (the Board by phase of the Sfera, pezzo 9: a column
   * is the same phase in every project): the state of a task in the phase `groupId`, in its own project. */
  stateIdOf?: (issue: TIssue, groupId: string) => string;
};

/** The bar of the closed phases, on the left of the board: it stays there when the board scrolls. */
export const AtlanteClosedPhasesBar = observer(function AtlanteClosedPhasesBar(props: TBarProps) {
  const { phases, className } = props;
  const droppable = !!props.handleOnDrop;
  const { t } = useTranslation();
  const barRef = useRef<HTMLDivElement>(null);
  const [preview, setPreview] = useState<{ id: string; anchor: HTMLElement } | null>(null);
  // The press on a square closes its open preview first (Plane's popover, a press outside): the click that
  // follows must not open it again.
  const closed = useRef({ id: "", at: 0 });
  const [drag, setDrag] = useState<"off" | "on" | "closing">("off");
  const squares = phases.squares;
  const closePreview = () =>
    setPreview((now) => {
      if (now) closed.current = { id: now.id, at: Date.now() };
      return null;
    });

  // A card picked up on the board: the bar widens over the board with the closed phases to leave it on.
  useEffect(() => {
    if (!droppable) return;
    return monitorForElements({
      canMonitor: ({ source }) => source.data?.type === "ISSUE",
      onDragStart: () => {
        setPreview(null);
        setDrag("on");
      },
      onDrop: ({ location }) => {
        // Left on Fatto: the bar stays open while the tick appears and the card flies into Fatto (pezzo 7).
        const closing = !!location.current.dropTargets[0]?.data?.atlanteDone && !reducedMotion();
        window.setTimeout(
          () => {
            setDrag("closing");
            window.setTimeout(() => setDrag("off"), reducedMotion() ? 0 : MOTION.barClose);
          },
          closing ? NOTICE_AFTER_FLIGHT : 0
        );
      },
    });
  }, [droppable]);

  if (squares.length === 0) return null;
  return (
    <div
      className={cn("sticky left-0 z-[3] flex-shrink-0", className ?? "self-stretch bg-surface-2 pt-3 pl-page-x")}
      data-atlante="closed-phases"
    >
      <TooltipProvider delay={MOTION.tooltipDelay}>
        <div
          ref={barRef}
          className="flex w-11 flex-col items-center gap-2 rounded-lg bg-layer-1 px-1.5 py-2"
          role="toolbar"
          aria-label={t("atlante.closed_phases.bar")}
          aria-orientation="vertical"
        >
          {squares.map((phase) => (
            <PhaseSquare
              key={phase.id}
              phase={phase}
              active={preview?.id === phase.id}
              arrived={phases.arrived === phase.id}
              leaving={phases.leaving === phase.id}
              bumped={phases.bumped === phase.id}
              green={phases.green === phase.id}
              hideTooltip={!!preview || drag !== "off"}
              onClick={(anchor) => {
                if (closed.current.id === phase.id && Date.now() - closed.current.at < 400) return;
                setPreview((now) => (now?.id === phase.id ? null : { id: phase.id, anchor }));
              }}
            />
          ))}
        </div>
      </TooltipProvider>
      {preview && (
        <PhasePreview
          {...props}
          phase={squares.find((phase) => phase.id === preview.id) ?? phases.phases.find((p) => p.id === preview.id)}
          anchor={preview.anchor}
          bar={barRef.current}
          onClose={closePreview}
        />
      )}
      {drag !== "off" && barRef.current && (
        <DragBar {...props} squares={squares} bar={barRef.current} closing={drag === "closing"} />
      )}
    </div>
  );
});

function PhaseSquare({
  phase,
  active,
  arrived,
  leaving,
  bumped,
  green,
  hideTooltip,
  onClick,
}: {
  phase: TBoardPhase;
  active: boolean;
  arrived: boolean;
  leaving: boolean;
  bumped: boolean;
  green: boolean;
  hideTooltip: boolean;
  onClick: (anchor: HTMLElement) => void;
}) {
  const { t } = useTranslation();
  const wrapRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const badgeRef = useRef<HTMLSpanElement>(null);
  const count = phase.count ?? 0;

  // Closed by hand: the square enters the bar with a halo. Opened: it leaves.
  useLayoutEffect(() => {
    if (arrived) {
      animate(
        wrapRef.current,
        [
          { height: "0px", opacity: 0 },
          { height: "32px", opacity: 1 },
        ],
        MOTION.squareInOut,
        EASE_OUT
      );
      animate(buttonRef.current, [{ transform: "scale(0.6)" }, { transform: "none" }], MOTION.squareInOut, EASE_OUT);
      animate(
        buttonRef.current,
        [
          { boxShadow: "0 0 0 3px color-mix(in srgb, var(--border-color-accent-strong) 35%, transparent)" },
          { boxShadow: "0 0 0 3px transparent" },
        ],
        MOTION.halo,
        "ease"
      );
    }
  }, [arrived]);
  useLayoutEffect(() => {
    if (leaving)
      animate(
        wrapRef.current,
        [
          { height: "32px", opacity: 1, marginTop: "0px" },
          { height: "0px", opacity: 0, marginTop: "-8px" },
        ],
        MOTION.squareInOut,
        EASE_STANDARD
      )?.addEventListener("finish", () => wrapRef.current?.style.setProperty("display", "none"));
  }, [leaving]);
  useEffect(() => {
    if (bumped)
      animate(
        badgeRef.current,
        [{ transform: "scale(1)" }, { transform: "scale(1.35)" }, { transform: "scale(1)" }],
        200,
        EASE_OUT
      );
  }, [bumped]);

  const label = count
    ? t("atlante.closed_phases.tooltip_count", { name: phase.name, count })
    : t("atlante.closed_phases.tooltip_none", { name: phase.name });
  return (
    <div ref={wrapRef} className="h-8" data-atlante="closed-phase" data-phase={phase.id}>
      <Tooltip
        label={label}
        // An empty phase has nothing to see: no "Clic per vederla".
        shortcut={count ? t("atlante.closed_phases.tooltip_hint") : undefined}
        layout="stacked"
        side="right"
        sideOffset={8}
        disabled={hideTooltip}
      >
        <button
          ref={buttonRef}
          type="button"
          aria-label={label}
          aria-expanded={active}
          className={cn(
            "relative inline-flex size-8 items-center justify-center rounded-lg border border-transparent bg-layer-3 transition-colors duration-[600ms] hover:bg-layer-1-active",
            { "border-accent-strong bg-accent-subtle hover:bg-accent-subtle": active },
            // A task just closed in Fatto: green, then back like the others (pezzo 7).
            { "border-success-strong bg-success-subtle transition-none hover:bg-success-subtle": green }
          )}
          onClick={(event) => {
            event.stopPropagation();
            onClick(event.currentTarget);
          }}
        >
          <span className="flex size-4 items-center justify-center">{phase.icon}</span>
          {count > 0 && (
            <span
              ref={badgeRef}
              className="absolute -right-[5px] -bottom-[5px] inline-flex h-4 min-w-4 items-center justify-center rounded-full border border-strong bg-layer-2 px-1 text-[10px] font-semibold text-secondary"
            >
              {count}
            </span>
          )}
        </button>
      </Tooltip>
    </div>
  );
}

/** The preview: Plane's popover next to the bar, over the board, without moving the columns. */
const PhasePreview = observer(function PhasePreview({
  phases,
  phase,
  anchor,
  bar,
  issuesMap,
  issueIdsOf,
  loadMoreIssues,
  isEpic = false,
  emptyText,
  onClose,
}: TBarProps & {
  phase: TBoardPhase | undefined;
  anchor: HTMLElement;
  bar: HTMLElement | null;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { isMobile } = usePlatformOS();
  const { handleRedirection } = useIssuePeekOverviewRedirection(isEpic);
  const [width, setWidth] = useState(320);
  const [all, setAll] = useState(false);
  // As wide as the header on one line, between 320 and 400 px: beyond that the name shortens. Measured when the
  // header appears (Plane's popover mounts it a moment after opening) and again once the fonts are loaded: the
  // header as it is, plus what the name needs to be whole; then 16 px on each side, the border, and 2 px more as
  // in the prototype, so a width rounded down never shortens the name.
  const measureHeader = useCallback(
    (header: HTMLDivElement | null) => {
      const name = header?.querySelector<HTMLElement>("[data-name]");
      if (!header || !name) return;
      const measure = () =>
        setWidth(previewWidth(header.offsetWidth + name.scrollWidth - name.clientWidth + 32 + 2 + 2));
      measure();
      void document.fonts?.ready.then(measure);
    },
    // oxlint-disable-next-line eslint-plugin-react-hooks/exhaustive-deps -- measured again for another phase or count
    [phase?.id, phase?.count]
  );
  if (!phase) return null;
  const ids = issueIdsOf(phase.id);
  const count = phase.count ?? ids.length;
  const shown = all ? ids : ids.slice(0, PREVIEW_CARDS);
  const others = count - shown.length;
  const anchorRect = anchor.getBoundingClientRect();
  const barRect = bar?.getBoundingClientRect();

  return (
    <Popover open onOpenChange={(open) => !open && onClose()}>
      <PopoverContent
        variant="rich"
        anchor={anchor}
        side="right"
        align="start"
        sideOffset={barRect ? barRect.right - anchorRect.right + 8 : 14}
        alignOffset={barRect ? Math.max(barRect.top - anchorRect.top, -12) : -12}
        collisionPadding={16}
      >
        <div
          className="flex max-h-[70vh] flex-col gap-2 overflow-y-auto"
          style={{ width: width - 34 }}
          data-atlante="closed-phase-preview"
        >
          <div ref={measureHeader} className="flex h-6 items-center gap-2 whitespace-nowrap">
            <span className="flex size-4 flex-none items-center justify-center">{phase.icon}</span>
            <span className="min-w-0 truncate text-body-sm-medium text-primary" title={phase.name} data-name>
              {phase.name}
            </span>
            <span className="flex-none text-body-xs-regular text-tertiary">{count}</span>
            <span className="ml-auto inline-flex flex-none items-center gap-1 pl-1">
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                onClick={() => {
                  onClose();
                  window.setTimeout(() => phases.open(phase.id), 60);
                }}
                label={t("atlante.closed_phases.open")}
                data-atlante="closed-phase-open"
              />
              <button
                type="button"
                className="inline-flex size-6 items-center justify-center rounded-md text-tertiary hover:bg-layer-transparent-hover"
                onClick={onClose}
                aria-label={t("atlante.closed_phases.close")}
              >
                <CloseOutline width={14} height={14} />
              </button>
            </span>
          </div>
          {ids.length === 0 ? (
            <div className="rounded-lg border border-dashed border-strong px-3 py-5 text-center text-body-xs-regular text-tertiary">
              {emptyText ?? t("atlante.closed_phases.empty")}
            </div>
          ) : (
            shown.map((id) => {
              const issue = issuesMap[id];
              if (!issue) return null;
              return (
                <button
                  key={id}
                  type="button"
                  className="block w-full rounded-lg border border-subtle bg-layer-2 p-3 text-left shadow-raised-100 hover:border-strong hover:shadow-raised-200"
                  onClick={() => {
                    onClose();
                    handleRedirection(workspaceSlug?.toString(), issue, isMobile);
                  }}
                >
                  <AtlanteKanbanCard issue={issue} updateIssue={undefined} isReadOnly />
                </button>
              );
            })
          )}
          {others > 0 && (
            <button
              type="button"
              className="self-start px-0.5 py-1 text-body-xs-medium text-accent-primary hover:underline"
              onClick={() => {
                setAll(true);
                if (ids.length < count) loadMoreIssues(phase.id);
              }}
            >
              {t("atlante.closed_phases.more", { count: others })}
            </button>
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
});

/** While a card is dragged: the bar widens over the board, without moving the columns, as wide as the longest
 * "Sposta in <fase>" it can show; the row under the pointer says where the card goes. */
const DragBar = observer(function DragBar({
  phases,
  squares,
  bar,
  issuesMap,
  handleOnDrop,
  updateIssue,
  stateIdOf = (_issue, groupId) => groupId,
  closing,
}: TBarProps & { squares: TBoardPhase[]; bar: HTMLElement; closing: boolean }) {
  const { t } = useTranslation();
  const { getProjectIdentifierById } = useProject();
  const { workspaceSlug } = useParams();
  const measureRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number | null>(null);
  const [hot, setHot] = useState<string | null>(null);
  // The row of Fatto where a task was just closed: it stays lit while the card flies into it.
  const [closedOn, setClosedOn] = useState<string | null>(null);
  // Every row keeps its square where the square of the bar is: what is under the pointer does not change.
  const place = dragPanelPlace(bar.getBoundingClientRect());

  useLayoutEffect(() => {
    const rows = [...(measureRef.current?.children ?? [])] as HTMLElement[];
    setWidth(dragBarWidth(Math.max(0, ...rows.map((row) => row.offsetWidth)) + 16 + 2));
  }, []);
  useLayoutEffect(() => {
    if (width !== null)
      animate(panelRef.current, [{ width: "44px" }, { width: `${width}px` }], MOTION.barOpen, EASE_OUT);
  }, [width]);
  // The card was left, or Esc: the bar closes again.
  useLayoutEffect(() => {
    if (closing && width !== null)
      animate(panelRef.current, [{ width: `${width}px` }, { width: "44px", opacity: 0 }], MOTION.barClose, EASE_IN);
  }, [closing, width]);

  const leave = (phaseId: string, source: GroupDropLocation, destination: GroupDropLocation) => {
    const issue = issuesMap[source.id ?? ""];
    const target = phases.phases.find((phase) => phase.id === phaseId);
    const from = phases.phases.find((phase) => phase.id === source.groupId);
    if (issue && closesTask(from?.group, target?.group)) return close(issue, phaseId, source, destination);
    void handleOnDrop?.(source, destination);
    const stays = phases.received(phaseId);
    if (!issue) return;
    if (stays) {
      const code = `${getProjectIdentifierById(issue.project_id) ?? ""}-${issue.sequence_id}`;
      const name = target?.name ?? "";
      // Annulla: back to its phase and to its place in it.
      const order = issue.sort_order;
      setToast({
        type: "success",
        title: t("atlante.closed_phases.moved", { code, phase: name }),
        actionItems: [
          {
            label: t("atlante.closed_phases.undo"),
            onClick: () =>
              void updateIssue?.(issue.project_id, issue.id, {
                state_id: stateIdOf(issue, source.groupId),
                sort_order: order,
              }),
          },
        ],
      });
    } else {
      highlightIssueOnDrop(getIssueBlockId(issue.id, phaseId, "null"), true);
    }
  };

  /** Left on Fatto (pezzo 7): no window, no confirmation. The tick and the flight are the card's (drag-ghost.tsx);
   * when the card is in Fatto its number goes up and the square stays green; then the notice with Annulla. */
  const close = (issue: TIssue, phaseId: string, source: GroupDropLocation, destination: GroupDropLocation) => {
    setClosedOn(phaseId);
    const order = issue.sort_order;
    const flight = reducedMotion() ? 0 : NOTICE_AFTER_FLIGHT;
    window.setTimeout(() => {
      // Fatto closed because it was empty opens as a column: the card arrives there, with the tick and the halo.
      if (!phases.received(phaseId, true))
        window.setTimeout(() => greetInColumn(getIssueBlockId(issue.id, phaseId, "null")), MOTION.columnOpen + 20);
    }, flight);
    void closeTask({
      workspaceSlug: workspaceSlug?.toString() ?? "",
      projectId: issue.project_id ?? "",
      issueId: issue.id,
      fromStateId: stateIdOf(issue, source.groupId ?? ""),
      toStateId: stateIdOf(issue, phaseId),
      code: `${getProjectIdentifierById(issue.project_id) ?? ""}-${issue.sequence_id}`,
      name: issue.name,
      move: () => handleOnDrop?.(source, destination),
      undo: () =>
        updateIssue?.(issue.project_id, issue.id, {
          state_id: stateIdOf(issue, source.groupId),
          sort_order: order,
        }),
      noticeAfter: flight,
      t,
    });
  };

  // Over Fatto the row says "Chiudi in Fatto", in green (pezzo 7); over the others "Sposta in <fase>".
  const rowLabel = (phase: TBoardPhase) =>
    phase.group === "completed"
      ? t("atlante.closing.close_in", { phase: phase.name })
      : t("atlante.closed_phases.move_to", { phase: phase.name });

  return createPortal(
    <>
      {/* The longest text each row can show, measured once: the bar does not change from row to row. */}
      <div ref={measureRef} aria-hidden className="pointer-events-none invisible fixed top-0 left-0 flex flex-col">
        {squares.map((phase) => (
          <DragRowContent key={phase.id} phase={phase} label={rowLabel(phase)} hot />
        ))}
      </div>
      {width !== null && (
        <div
          ref={panelRef}
          className="fixed z-[90] flex flex-col overflow-hidden rounded-lg bg-layer-1 p-2 shadow-overlay-200"
          style={{ left: place.left, top: place.top, width }}
          data-atlante="closed-phases-drag"
        >
          {/* 20 px high (DRAG_PANEL.hint): the rows start where the squares of the bar are. */}
          <span className="atlante-fade-in flex h-5 flex-none items-center px-1 text-caption-sm-regular whitespace-nowrap text-tertiary">
            {t("atlante.closed_phases.drag_hint")}
          </span>
          {squares.map((phase) => (
            <DragRow
              key={phase.id}
              phase={phase}
              hot={hot === phase.id || closedOn === phase.id}
              flash={closedOn === phase.id}
              label={hot === phase.id || closedOn === phase.id ? rowLabel(phase) : phase.name}
              onHot={(on) => setHot((now) => (on ? phase.id : now === phase.id ? null : now))}
              onLeave={(source, destination) => leave(phase.id, source, destination)}
            />
          ))}
        </div>
      )}
    </>,
    document.body
  );
});

function DragRow({
  phase,
  hot,
  flash = false,
  label,
  onHot,
  onLeave,
}: {
  phase: TBoardPhase;
  hot: boolean;
  flash?: boolean;
  label: string;
  onHot: (on: boolean) => void;
  onLeave: (source: GroupDropLocation, destination: GroupDropLocation) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const handlers = useRef({ onHot, onLeave });
  handlers.current = { onHot, onLeave };
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    // The same data as Plane's columns: Plane's own drop handler moves the card to this phase.
    return dropTargetForElements({
      element,
      getData: () => ({
        groupId: phase.id,
        subGroupId: "null",
        columnId: `${phase.id}__null`,
        type: "COLUMN",
        atlanteClosedPhase: true,
        // Fatto: leaving the card here closes the task (pezzo 7).
        atlanteDone: phase.group === "completed",
      }),
      onDragEnter: () => handlers.current.onHot(true),
      onDragLeave: () => handlers.current.onHot(false),
      onDrop: (payload) => {
        handlers.current.onHot(false);
        const source = getSourceFromDropPayload(payload);
        const destination = getDestinationFromDropPayload(payload);
        if (source && destination && source.groupId !== destination.groupId)
          handlers.current.onLeave(source, destination);
      },
    });
  }, [phase.id, phase.group]);
  return (
    // 40 px, as far apart as the squares of the bar (BAR.pitch), one right under the other.
    <div ref={ref} data-phase={phase.id} className="flex h-10 flex-none flex-col justify-center">
      <DragRowContent phase={phase} label={label} hot={hot} flash={flash} />
    </div>
  );
}

function DragRowContent({
  phase,
  label,
  hot,
  flash = false,
}: {
  phase: TBoardPhase;
  label: string;
  hot: boolean;
  flash?: boolean;
}): ReactElement {
  const count = phase.count ?? 0;
  const done = phase.group === "completed";
  return (
    <div
      className={cn(
        "flex h-9 items-center gap-2 rounded-lg border border-dashed border-strong-1 bg-surface-1 pr-2 pl-[3px] whitespace-nowrap transition-colors duration-100",
        { "border-2 border-accent-strong bg-accent-subtle pr-[7px] pl-[2px]": hot && !done },
        // Fatto: green while the card is over it, lit when the card is left there (pezzo 7).
        { "border-2 border-success-strong bg-success-subtle pr-[7px] pl-[2px]": hot && done },
        { "bg-success-subtle-1": flash }
      )}
      data-atlante="closed-phase-row"
    >
      <span className="inline-flex size-8 flex-none items-center justify-center rounded-lg bg-layer-3">
        {phase.icon}
      </span>
      <span
        className={cn("atlante-fade-in min-w-0 truncate text-secondary", {
          "font-semibold text-accent-primary": hot && !done,
          "font-semibold text-success-primary": hot && done,
        })}
        // 12.5 px as in the design: as a class, Plane's class merger took it for the color and dropped it (16 px).
        style={{ fontSize: "12.5px" }}
      >
        {label}
      </span>
      {count > 0 && <span className="ml-auto flex-none pl-2 text-caption-sm-regular text-tertiary">{count}</span>}
    </div>
  );
}
