/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { draggable, dropTargetForElements } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { disableNativeDragPreview } from "@atlaskit/pragmatic-drag-and-drop/element/disable-native-drag-preview";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { AddOutline, ArrowCollapseOutline, ChevronDownOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { ControlLink } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import type { TIssue, TStateGroups } from "@plane/types";
import { cn, generateWorkItemLink } from "@plane/utils";
import type { GroupDropLocation } from "@/components/issues/issue-layouts/utils";
import {
  getDestinationFromDropPayload,
  getIssueBlockId,
  getSourceFromDropPayload,
} from "@/components/issues/issue-layouts/utils";
import { useProject } from "@/hooks/store/use-project";
import {
  AtlanteClosedPhasesBar,
  AtlanteClosedPhasesProvider,
  AtlanteCollapseHint,
  useAtlanteClosedPhases,
} from "@/atlante/components/board/closed-phases";
import { AtlanteDragGhost } from "@/atlante/components/board/drag-ghost";
import { monthBlocks } from "@/atlante/calendar";
import { closeTask, closesTask, greetInColumn } from "@/atlante/closing";
import { cellOrder, isLate } from "@/atlante/sfera";
import { inPhase, targetState } from "@/atlante/sfera-views";
import type { TSferaOptions } from "@/atlante/sfera-options";
import type { TAtlanteBoardIssue, TAtlantePhaseColumn, TAtlantePhaseStates } from "@/atlante/types";
import type { TBoardRow } from "./board";

type Props = {
  options: TSferaOptions;
  rows: TBoardRow[];
  /** Without rows: one block, no header (Righe per: Nessuna). */
  plain: boolean;
  /** 206 px, as the columns of the Sfera. */
  width: number;
  /** The real phases of the kind of work chosen, in the order of the path. */
  columns: TAtlantePhaseColumn[];
  /** For each project the state of every phase: where a card left on a column goes. */
  states: TAtlantePhaseStates | undefined;
  renderCard: (issue: TAtlanteBoardIssue) => ReactNode;
  onOpen: (issue: TAtlanteBoardIssue) => void;
  /** Saves the task in another state of its project: the rules of the phase are the server's. */
  saveState: (issue: TAtlanteBoardIssue, stateId: string) => Promise<void>;
  /** Whether the person can move the tasks of a project (its team, not a guest), as in the board of the project. */
  canMove: (projectId: string | null | undefined) => boolean;
  /** The + on top of a column: a new task born in that phase. */
  onAdd: (column: TAtlantePhaseColumn) => void;
  /** The day of the board, to say which tasks are late. */
  today: string;
};

const NO_ROW = "null";

/** The icon of a phase: Plane's circle of its group, in the color of the phase, as in the board of the project. */
export function PhaseIcon({ column, className }: { column: TAtlantePhaseColumn; className?: string }) {
  return (
    <StateGroupIcon
      stateGroup={column.group as TStateGroups}
      color={column.color}
      className={cn("size-4 shrink-0", className)}
    />
  );
}

/** A card of the Board by phase: as in the board of the project, it is picked up and left on another phase. Atlante
 * draws the card that follows the pointer (drag-ghost.tsx): the browser's picture of it is hidden. */
const DragCard = observer(function DragCard(props: {
  issue: TAtlanteBoardIssue;
  row: string;
  phase: string;
  movable: boolean;
  onOpen: Props["onOpen"];
  children: ReactNode;
}) {
  const { issue, row, phase, movable, onOpen, children } = props;
  const { workspaceSlug } = useParams();
  const { getProjectIdentifierById } = useProject();
  const ref = useRef<HTMLAnchorElement>(null);
  const [dragging, setDragging] = useState(false);
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    return draggable({
      element,
      canDrag: () => movable,
      // The same data as Plane's cards, so the bar of the closed phases and the card that follows the pointer work
      // as in the board of the project; the row, because a card stays in its own.
      getInitialData: () => ({ id: issue.id, type: "ISSUE", atlanteRow: row }),
      onGenerateDragPreview: ({ nativeSetDragImage }) => disableNativeDragPreview({ nativeSetDragImage }),
      onDragStart: () => setDragging(true),
      onDrop: () => setDragging(false),
    });
  }, [issue.id, movable, row]);
  const href = generateWorkItemLink({
    workspaceSlug: workspaceSlug?.toString(),
    projectId: issue.project_id,
    issueId: issue.id,
    projectIdentifier: getProjectIdentifierById(issue.project_id),
    sequenceId: issue.sequence_id,
  });
  return (
    <ControlLink
      ref={ref}
      // The name Plane gives its cards: the halo of a task closed in Fatto finds it.
      id={getIssueBlockId(issue.id, phase, NO_ROW)}
      href={href}
      onClick={() => onOpen(issue)}
      className={cn(
        "group/kanban-block relative block w-full rounded-lg border border-subtle bg-layer-2 p-3 text-13 shadow-raised-100 transition-all hover:border-strong hover:shadow-raised-200",
        { "cursor-grab": movable }
      )}
      data-atlante="board-card"
      data-dragging={dragging}
    >
      {children}
    </ControlLink>
  );
});

/** A cell: the cards of a person (or client...) in a phase. A card of the same row can be left here; from another
 * row, or from a project that does not have this phase, it cannot: it goes back to its place. */
function PhaseCell(props: {
  row: string;
  column: TAtlantePhaseColumn;
  issues: TAtlanteBoardIssue[];
  accepts: (issueId: string, fromRow: string, row: string, phase: string) => boolean;
  canMove: Props["canMove"];
  renderCard: Props["renderCard"];
  onOpen: Props["onOpen"];
  onLeave: (source: GroupDropLocation, destination: GroupDropLocation) => void;
}) {
  const { row, column, issues, accepts, canMove, renderCard, onOpen, onLeave } = props;
  const { t } = useTranslation();
  const { getProjectIdentifierById } = useProject();
  const ref = useRef<HTMLDivElement>(null);
  const [all, setAll] = useState(false);
  const [over, setOver] = useState(false);
  const handlers = useRef({ accepts, onLeave });
  handlers.current = { accepts, onLeave };
  const done = column.group === "completed";
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    return dropTargetForElements({
      element,
      // As Plane's columns: the phase is the group; the row takes the place of Plane's sub-group.
      getData: () => ({
        groupId: column.key,
        subGroupId: row,
        columnId: `${column.key}__${row}`,
        type: "COLUMN",
        // Fatto: leaving the card here closes the task (pezzo 7).
        atlanteDone: done,
      }),
      canDrop: ({ source }) =>
        source.data?.type === "ISSUE" &&
        handlers.current.accepts(String(source.data.id), String(source.data.atlanteRow), row, column.key),
      onDragEnter: () => setOver(true),
      onDragLeave: () => setOver(false),
      onDrop: (payload) => {
        setOver(false);
        const source = getSourceFromDropPayload(payload);
        const destination = getDestinationFromDropPayload(payload);
        if (source && destination && source.groupId !== destination.groupId)
          handlers.current.onLeave(source, destination);
      },
    });
  }, [column.key, done, row]);
  // Always the same cards in sight: the most late first, then by delivery (prova del pezzo 9, segnalazione 5).
  const ordered = cellOrder(
    issues,
    (issue) => `${getProjectIdentifierById(issue.project_id) ?? ""}-${String(issue.sequence_id).padStart(6, "0")}`
  );
  const { shown, more } = all ? { shown: ordered, more: 0 } : monthBlocks(ordered);
  return (
    <div
      ref={ref}
      className={cn("flex min-h-9 min-w-0 flex-col gap-2 rounded-lg outline-2 outline-offset-2 outline-transparent", {
        "outline-accent-strong": over && !done,
        "outline-success-strong": over && done,
      })}
      data-phase={column.key}
      data-atlante="board-cell"
    >
      {issues.length === 0 && (
        <span className="flex h-9 items-center justify-center rounded-lg border border-dashed border-subtle text-caption-md-regular text-placeholder">
          {t("atlante.sfera.none")}
        </span>
      )}
      {shown.map((issue) => (
        <DragCard
          key={issue.id}
          issue={issue}
          row={row}
          phase={column.key}
          movable={canMove(issue.project_id)}
          onOpen={onOpen}
        >
          {renderCard(issue)}
        </DragCard>
      ))}
      {more > 0 && (
        <button
          type="button"
          onClick={() => setAll(true)}
          className="w-fit px-1 text-left text-caption-md-regular text-tertiary hover:text-secondary"
          data-atlante="board-more"
        >
          {more === 1 ? t("atlante.sfera.one_more") : t("atlante.sfera.more", { count: more })}
        </button>
      )}
    </div>
  );
}

/** The Board by phase (compito 03, pezzo 9; docs/proposta-bacheca-di-reparto.md: "Produzione video"): with one kind
 * of work the columns are the real phases of its template, in the order of the path; the empty ones and the ones
 * closed by hand are squares in the bar on the left, as in the board of the project. A card is dragged from a phase
 * to another with the rules of the board of the project ("Chiudi in Fatto" and its notice with Annulla included);
 * from a row to another it is not dragged. */
export const AtlantePhaseBoard = observer(function AtlantePhaseBoard(props: Props) {
  const { options, rows, plain, width, columns, states, renderCard, onOpen, saveState, canMove, onAdd, today } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { getProjectIdentifierById } = useProject();
  const all = rows.flatMap((row) => row.issues);
  const byId = Object.fromEntries(all.map((issue) => [issue.id, issue]));
  // Fatto is closed in the bar, as in the Sfera by moment (Rick, 31 October), until the person opens it: for this
  // visit only. The other phases are closed by hand, and a saved view remembers them.
  const doneKeys = columns.filter((column) => column.group === "completed").map((column) => column.key);
  const collapsed = [
    ...options.closedPhases.filter((key) => !doneKeys.includes(key)),
    ...(options.doneOpen ? [] : doneKeys),
  ];
  const bar = useAtlanteClosedPhases({
    enabled: true,
    loading: false,
    phases: columns.map((column) => ({
      id: column.key,
      name: column.name,
      icon: <PhaseIcon column={column} />,
      count: inPhase(all, column.key).length,
      group: column.group,
    })),
    collapsed,
    toggleCollapsed: (_which, key) =>
      doneKeys.includes(key) ? options.setDoneOpen(!options.doneOpen) : options.togglePhase(key),
  });
  const open = columns.filter((column) => !bar.isClosedColumn(column.key));
  const openKeys = new Set(open.map((column) => column.key));
  // A row is what it shows: the cards of the open columns. "N task" and "N in ritardo" count those, and a person
  // whose tasks are all in the closed phases has no row (their tasks are in the numbers of the bar).
  const shownOf = (issues: TAtlanteBoardIssue[]) => issues.filter((issue) => openKeys.has(issue.atlante_phase ?? ""));
  const shownRows = plain ? rows : rows.filter((row) => shownOf(row.issues).length > 0);
  const grid = { gridTemplateColumns: `repeat(${Math.max(open.length, 1)}, ${width}px)` };
  const stateOf = (issue: TIssue, key: string) => targetState(states, issue, key) ?? key;
  const codeOf = (issue: TAtlanteBoardIssue) =>
    `${getProjectIdentifierById(issue.project_id) ?? ""}-${issue.sequence_id}`;

  /** A card left on a closed phase of the bar: the bar moves it, with its own notice and Annulla. */
  const moveFromBar = async (source: GroupDropLocation, destination: GroupDropLocation) => {
    const issue = byId[source.id ?? ""];
    const stateId = issue && destination.groupId ? targetState(states, issue, destination.groupId) : undefined;
    if (issue && stateId) await saveState(issue, stateId);
  };

  /** A card left on an open column: it changes phase as in the board of the project. On Fatto the task is closed:
   * the tick, the green halo and the notice with Annulla (pezzo 7), from here too. */
  const leaveOnColumn = (source: GroupDropLocation, destination: GroupDropLocation) => {
    const issue = byId[source.id ?? ""];
    const target = columns.find((column) => column.key === destination.groupId);
    const from = columns.find((column) => column.key === source.groupId);
    const stateId = issue && target ? targetState(states, issue, target.key) : undefined;
    if (!issue || !target || !stateId) return;
    if (closesTask(from?.group, target.group)) {
      const before = issue.state_id ?? "";
      void closeTask({
        workspaceSlug: workspaceSlug?.toString() ?? "",
        projectId: issue.project_id ?? "",
        issueId: issue.id,
        fromStateId: before,
        toStateId: stateId,
        code: codeOf(issue),
        name: issue.name,
        move: async () => {
          await saveState(issue, stateId);
          window.requestAnimationFrame(() => greetInColumn(getIssueBlockId(issue.id, target.key, NO_ROW)));
        },
        undo: () => saveState({ ...issue, state_id: stateId }, before),
        t,
      });
      return;
    }
    void saveState(issue, stateId).catch(() => undefined);
  };

  /** Where a card can be left: its own row only (the cell it comes from included, where nothing happens), and only
   * the phases its project has. */
  const accepts = (issueId: string, fromRow: string, row: string, phase: string) => {
    const issue = byId[issueId];
    if (!issue || fromRow !== row) return false;
    return issue.atlante_phase === phase || !!targetState(states, issue, phase);
  };

  return (
    <div className="flex min-w-fit" data-atlante="phase-board">
      <AtlanteDragGhost />
      <AtlanteClosedPhasesProvider value={bar}>
        {bar.enabled && (
          <AtlanteClosedPhasesBar
            phases={bar}
            issuesMap={byId}
            issueIdsOf={(key) => inPhase(all, key).map((issue) => issue.id)}
            handleOnDrop={moveFromBar}
            updateIssue={async (_projectId, issueId, data) => {
              const issue = byId[issueId];
              if (issue && data.state_id) await saveState(issue, data.state_id);
            }}
            stateIdOf={stateOf}
            loadMoreIssues={() => undefined}
            className="top-0 self-start bg-surface-1 pr-3"
          />
        )}
        <div className="flex flex-col gap-2">
          <div className="sticky top-0 z-[2] grid gap-3 bg-surface-1 pb-1" style={grid}>
            {open.map((column) => (
              <div
                key={column.key}
                className={cn(
                  "group/phase relative flex h-10 items-center gap-1.5 rounded-lg bg-layer-1 px-2",
                  bar.columnClass(column.key)
                )}
                data-atlante="board-column"
                data-atlante-column={column.key}
                data-phase={column.key}
              >
                <PhaseIcon column={column} />
                <span className="truncate text-body-sm-medium text-primary" title={column.name}>
                  {column.name}
                </span>
                <span className="text-caption-md-regular text-tertiary">{inPhase(all, column.key).length}</span>
                {/* Shown while the pointer is on the header (or with the keyboard), over the number on the right: the
                    name of the phase does not move and stays whole, "Copertina in grafica" too (prova del pezzo 9,
                    segnalazione 9). */}
                <span className="absolute inset-y-0 right-1 hidden items-center gap-0.5 bg-layer-1 group-focus-within/phase:flex group-hover/phase:flex">
                  <AtlanteCollapseHint>
                    <button
                      type="button"
                      onClick={() => bar.toggle("group_by", column.key)}
                      className="flex size-[18px] items-center justify-center rounded-sm text-tertiary hover:bg-layer-transparent-hover"
                      aria-label={t("atlante.closed_phases.collapse")}
                      data-atlante="phase-close"
                    >
                      <ArrowCollapseOutline width={14} height={14} />
                    </button>
                  </AtlanteCollapseHint>
                  {column.group !== "completed" && (
                    <button
                      type="button"
                      onClick={() => onAdd(column)}
                      className="flex size-[18px] items-center justify-center rounded-sm text-tertiary hover:bg-layer-transparent-hover"
                      aria-label={t("atlante.sfera.views.new_task_in", { phase: column.name })}
                      title={t("atlante.sfera.views.new_task_in", { phase: column.name })}
                      data-atlante="phase-add"
                    >
                      <AddOutline width={14} height={14} />
                    </button>
                  )}
                </span>
              </div>
            ))}
          </div>
          {open.length > 0 && shownRows.length === 0 && (
            <p className="py-6 text-body-sm-regular text-tertiary" data-atlante="phase-board-empty">
              {t("atlante.sfera.views.no_task")}
            </p>
          )}
          {open.length === 0 && (
            <p className="py-6 text-body-sm-regular text-tertiary" data-atlante="phase-board-none">
              {t("atlante.sfera.views.no_open_phase")}
            </p>
          )}
          {shownRows.map((row) => {
            const closed = !plain && options.closed.includes(row.key);
            const late = shownOf(row.issues).filter((issue) => isLate(issue, today)).length;
            return (
              <section key={row.key} className="flex flex-col gap-2" data-atlante="board-row">
                {!plain && (
                  <button
                    type="button"
                    onClick={() => options.toggleClosed(row.key)}
                    className="flex items-center gap-2 border-b border-subtle py-2 text-left"
                    aria-expanded={!closed}
                  >
                    {closed ? (
                      <ChevronRightOutline width={14} height={14} className="text-tertiary" />
                    ) : (
                      <ChevronDownOutline width={14} height={14} className="text-tertiary" />
                    )}
                    {row.header}
                    <span className="text-caption-md-regular text-tertiary">
                      {t("atlante.sfera.tasks", { count: shownOf(row.issues).length })}
                    </span>
                    {late > 0 && (
                      <span className="text-caption-md-regular text-danger-primary">
                        · {t("atlante.sfera.late", { count: late })}
                      </span>
                    )}
                  </button>
                )}
                {!closed && (
                  <div className="grid items-start gap-3 pb-2" style={grid}>
                    {open.map((column) => (
                      <PhaseCell
                        key={column.key}
                        row={row.key}
                        column={column}
                        issues={inPhase(row.issues, column.key)}
                        accepts={accepts}
                        canMove={canMove}
                        renderCard={renderCard}
                        onOpen={onOpen}
                        onLeave={leaveOnColumn}
                      />
                    ))}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      </AtlanteClosedPhasesProvider>
    </div>
  );
});
