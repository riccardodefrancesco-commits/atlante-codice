/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { ChevronDownOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { ControlLink } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn, generateWorkItemLink } from "@plane/utils";
import { useProject } from "@/hooks/store/use-project";
import {
  AtlanteClosedPhasesBar,
  AtlanteClosedPhasesProvider,
  AtlanteCollapseHint,
  useAtlanteClosedPhases,
} from "@/atlante/components/board/closed-phases";
import { monthBlocks } from "@/atlante/calendar";
import type { TSferaOptions } from "@/atlante/sfera-options";
import type { TAtlanteBoardIssue, TAtlanteMoment } from "@/atlante/types";
import { cellOrder } from "@/atlante/sfera";
import { MomentIcon, OPEN_MOMENTS } from "./moments";

export type TBoardRow = {
  key: string;
  /** The code of the client or the photo, then the name. */
  header: ReactNode;
  issues: TAtlanteBoardIssue[];
  late: number;
};

type Props = {
  options: TSferaOptions;
  rows: TBoardRow[];
  /** Without rows: one block, no header (Righe per: Nessuna). */
  plain: boolean;
  /** 206 px in the Sfera, 196 px in Il tuo lavoro: five columns in a screen of 1440. */
  width: number;
  renderCard: (issue: TAtlanteBoardIssue) => ReactNode;
  onOpen: (issue: TAtlanteBoardIssue) => void;
  /** "Mostra le fatte", when it is not the board's own: Il tuo lavoro has one for all its views. */
  showDone?: boolean;
};

/** The box of a card, as in Plane's board: a click opens the task in the panel on the right; with Cmd or Ctrl, in
 * a new tab. On the way: dashed and transparent. */
const CardLink = observer(function CardLink(props: {
  issue: TAtlanteBoardIssue;
  onOpen: Props["onOpen"];
  children: ReactNode;
}) {
  const { issue, onOpen, children } = props;
  const { workspaceSlug } = useParams();
  const { getProjectIdentifierById } = useProject();
  const href = generateWorkItemLink({
    workspaceSlug: workspaceSlug?.toString(),
    projectId: issue.project_id,
    issueId: issue.id,
    projectIdentifier: getProjectIdentifierById(issue.project_id),
    sequenceId: issue.sequence_id,
  });
  return (
    <ControlLink
      href={href}
      onClick={() => onOpen(issue)}
      className={cn(
        "block w-full rounded-lg border p-3 text-13 shadow-raised-100 transition-all hover:border-strong hover:shadow-raised-200",
        issue.atlante_part === "arrivo"
          ? "border-dashed border-strong-1 bg-transparent shadow-none"
          : "border-subtle bg-layer-2"
      )}
      data-atlante="board-card"
      data-part={issue.atlante_part}
    >
      {children}
    </ControlLink>
  );
});

/** A cell: up to three cards all; with more, two and "+ N altre", which opens the others. */
function Cell(props: { issues: TAtlanteBoardIssue[]; renderCard: Props["renderCard"]; onOpen: Props["onOpen"] }) {
  const { issues, renderCard, onOpen } = props;
  const { t } = useTranslation();
  const { getProjectIdentifierById } = useProject();
  const [all, setAll] = useState(false);
  if (!issues.length)
    return (
      <span className="flex h-9 items-center justify-center rounded-lg border border-dashed border-subtle text-caption-md-regular text-placeholder">
        {t("atlante.sfera.none")}
      </span>
    );
  // Always the same cards in sight: the most late first, then by delivery (prova del pezzo 9, segnalazione 5).
  const ordered = cellOrder(
    issues,
    (issue) => `${getProjectIdentifierById(issue.project_id) ?? ""}-${String(issue.sequence_id).padStart(6, "0")}`
  );
  const { shown, more } = all ? { shown: ordered, more: 0 } : monthBlocks(ordered);
  return (
    <>
      {shown.map((issue) => (
        <CardLink key={issue.id} issue={issue} onOpen={onOpen}>
          {renderCard(issue)}
        </CardLink>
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
    </>
  );
}

function byMoment(issues: TAtlanteBoardIssue[], moment: TAtlanteMoment) {
  return issues.filter((issue) => issue.atlante_moment === moment);
}

const DONE = "fatto";

/** The Board by moment (regole_sfera.py): five columns, the same for everybody; rows by client, person, kind of work
 * or project. It is not dragged: a click opens the task. Fatto is closed in the bar on the left, the square of the
 * closed phases of the project board (Rick, 31 October): "Apri nella bacheca" opens it as the last column. */
export const AtlanteMomentBoard = observer(function AtlanteMomentBoard(props: Props) {
  const { options, rows, plain, width, renderCard, onOpen } = props;
  const showDone = props.showDone ?? options.showDoneColumn;
  const { t } = useTranslation();
  const all = rows.flatMap((row) => row.issues);
  const done = byMoment(all, "fatto");
  const doneBar = useAtlanteClosedPhases({
    enabled: showDone,
    loading: false,
    phases: [
      { id: DONE, name: t("atlante.sfera.moments.fatto"), icon: <MomentIcon moment="fatto" />, count: done.length },
    ],
    collapsed: options.doneOpen ? [] : [DONE],
    toggleCollapsed: () => options.setDoneOpen(!options.doneOpen),
  });
  const moments: TAtlanteMoment[] =
    showDone && !doneBar.isClosedColumn(DONE) ? [...OPEN_MOMENTS, "fatto"] : OPEN_MOMENTS;
  // "N task" of a row: the cards it shows, so the done ones only when the column Fatto is open.
  const shownOf = (issues: TAtlanteBoardIssue[]) =>
    moments.includes("fatto") ? issues : issues.filter((issue) => issue.atlante_moment !== "fatto");
  const grid = { gridTemplateColumns: `repeat(${moments.length}, ${width}px)` };

  return (
    <div className="flex min-w-fit" data-atlante="moment-board">
      <AtlanteClosedPhasesProvider value={doneBar}>
        {doneBar.enabled && (
          <AtlanteClosedPhasesBar
            phases={doneBar}
            issuesMap={Object.fromEntries(done.map((issue) => [issue.id, issue]))}
            issueIdsOf={() => done.map((issue) => issue.id)}
            updateIssue={undefined}
            loadMoreIssues={() => undefined}
            className="top-0 self-start bg-surface-1 pr-3"
            emptyText={t("atlante.sfera.done_none")}
          />
        )}
        <div className="flex flex-col gap-2">
          <div className="sticky top-0 z-[2] grid gap-3 bg-surface-1 pb-1" style={grid}>
            {moments.map((moment) =>
              moment === DONE ? (
                // Open: a click on its header closes it again, into the bar.
                <div key={moment} className="flex" data-atlante-column={DONE}>
                  <AtlanteCollapseHint>
                    <button
                      type="button"
                      onClick={() => doneBar.toggle("group_by", DONE)}
                      className="flex h-10 flex-1 items-center gap-2 rounded-lg bg-layer-1 px-2.5 text-left hover:bg-layer-1-hover"
                      data-atlante="board-column"
                      data-moment={moment}
                    >
                      <MomentIcon moment={moment} />
                      <span className="truncate text-body-sm-medium text-primary">
                        {t(`atlante.sfera.moments.${moment}`)}
                      </span>
                      <span className="text-caption-md-regular text-tertiary">{done.length}</span>
                    </button>
                  </AtlanteCollapseHint>
                </div>
              ) : (
                <div
                  key={moment}
                  className="flex h-10 items-center gap-2 rounded-lg bg-layer-1 px-2.5"
                  data-atlante="board-column"
                  data-moment={moment}
                >
                  <MomentIcon moment={moment} />
                  <span className="truncate text-body-sm-medium text-primary">
                    {t(`atlante.sfera.moments.${moment}`)}
                  </span>
                  <span className="text-caption-md-regular text-tertiary">{byMoment(all, moment).length}</span>
                </div>
              )
            )}
          </div>
          {rows.map((row) => {
            const closed = !plain && options.closed.includes(row.key);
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
                    {row.late > 0 && (
                      <span className="text-caption-md-regular text-danger-primary">
                        · {t("atlante.sfera.late", { count: row.late })}
                      </span>
                    )}
                  </button>
                )}
                {!closed && (
                  <div className="grid items-start gap-3 pb-2" style={grid}>
                    {moments.map((moment) => (
                      <div key={moment} className="flex min-w-0 flex-col gap-2" data-moment={moment}>
                        <Cell issues={byMoment(row.issues, moment)} renderCard={renderCard} onOpen={onOpen} />
                      </div>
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
