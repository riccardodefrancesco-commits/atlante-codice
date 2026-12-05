/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect } from "react";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { HourglassOutline, TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { cn } from "@plane/utils";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useMember } from "@/hooks/store/use-member";
import { useProjectState } from "@/hooks/store/use-project-state";
import { AtlanteKanbanCard } from "@/atlante/components/board/kanban-card";
import { shortDate } from "@/atlante/components/home/shared";
import { usePlaneFilters } from "@/atlante/hooks/use-plane-filters";
import { atlanteHomeService } from "@/atlante/services/home.service";
import { yourWorkBoardOptions } from "@/atlante/sfera-options";
import type { TSferaRows } from "@/atlante/sfera-options";
import { dated } from "@/atlante/text";
import type { TAtlanteBoardIssue } from "@/atlante/types";
import { yourWorkOptions } from "@/atlante/your-work-options";
import { AtlanteMomentBoard } from "./board";
import { applyQuickFilters } from "@/atlante/sfera";
import { AtlanteQuickFilters } from "./filters";
import { useRowsOf } from "./rows";
import { nameOf } from "./list";
import { RowsChoice } from "./sfera-page";

const PART_ORDER = { adesso: 0, arrivo: 1, fatta: 2 };
// Up to the width of the card, on two lines if the text is long ("Tocca a te, dopo Alessandra (in ritardo)").
const CHIP = "inline-flex min-h-5 max-w-full items-start gap-1 rounded-sm px-1.5 py-0.5 text-caption-sm-medium";

/** On the way: "Tocca a te dal 4 nov"; when the phase before is late, the day has passed: "Tocca a te, dopo Giulia
 * (in ritardo)". Done: "Hai finito il 22 ott", or "Chiusa da Davide il 22 ott" when someone else moved it on. */
const PartNote = observer(function PartNote({ issue, today }: { issue: TAtlanteBoardIssue; today: string }) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  if (issue.atlante_part === "arrivo") {
    const before = issue.assignee_ids?.[0] ? getUserDetails(issue.assignee_ids[0]) : undefined;
    const late = !!issue.target_date && issue.target_date < today;
    return (
      <span className={cn(CHIP, "border border-subtle text-secondary")} data-atlante="board-coming">
        <HourglassOutline width={12} height={12} className="mt-px shrink-0" />
        {late
          ? before
            ? t("atlante.sfera.your_work.coming_after_late", { name: nameOf(before) })
            : t("atlante.sfera.your_work.coming_late")
          : issue.target_date
            ? t("atlante.sfera.your_work.coming_from", dated("day", shortDate(issue.target_date)))
            : t("atlante.sfera.your_work.coming")}
      </span>
    );
  }
  const by = issue.atlante_done_by;
  const day = shortDate(issue.atlante_done_on);
  const doneToday = issue.atlante_done_on === today;
  return (
    <span className={cn(CHIP, "bg-success-subtle text-success-primary")} data-atlante="board-done">
      <TickOutline width={12} height={12} className="mt-px shrink-0" />
      {by
        ? doneToday
          ? t("atlante.sfera.your_work.closed_today", { name: by })
          : t("atlante.sfera.your_work.closed_on", { name: by, ...dated("day", day) })
        : doneToday
          ? t("atlante.sfera.your_work.done_today")
          : t("atlante.sfera.your_work.done_on", dated("day", day))}
    </span>
  );
});

/** Il tuo lavoro, view Board (screen 3, regole_sfera.py): the columns of the Sfera, only the tasks where the person
 * has a part. Their turn: the usual card. On the way: dashed, "Tocca a te dal...". Done this month: grey title and
 * "Hai finito...". It is not dragged. */
export const AtlanteYourWorkBoard = observer(function AtlanteYourWorkBoard(props: {
  workspaceSlug: string;
  userId: string;
}) {
  const { workspaceSlug, userId } = props;
  const { t } = useTranslation();
  const { setPeekIssue } = useIssueDetail();
  const { fetchWorkspaceStates } = useProjectState();
  const rowsOf = useRowsOf();
  const options = yourWorkBoardOptions;
  const filters = usePlaneFilters(EIssuesStoreType.PROFILE);
  useEffect(() => {
    options.load(userId);
    yourWorkOptions.load(userId);
  }, [options, userId]);
  useSWR(["ATLANTE_SFERA_STATES", workspaceSlug], () => fetchWorkspaceStates(workspaceSlug));
  const { data } = useSWR(["ATLANTE_YOUR_WORK_BOARD", workspaceSlug, userId, filters], () =>
    atlanteHomeService.getYourWorkBoard(workspaceSlug, userId, filters)
  );
  if (!data) return null;

  const shown = data.issues.filter(
    (issue) =>
      (yourWorkOptions.showComing || issue.atlante_part !== "arrivo") &&
      (yourWorkOptions.showDone || issue.atlante_part !== "fatta")
  );
  const issues = sortBy(applyQuickFilters(shown, options, { today: data.today, delivery: false }), (issue) =>
    issue.atlante_part ? PART_ORDER[issue.atlante_part] : 0
  );
  const rows: TSferaRows = options.rows === "cliente" ? "cliente" : "nessuna";

  return (
    <div className="flex h-full w-full flex-col overflow-hidden" data-atlante="your-work-board">
      <div className="flex flex-wrap items-center justify-between gap-3 px-6 pt-4 pb-3">
        <RowsChoice<TSferaRows>
          label={t("atlante.sfera.rows_by")}
          value={rows}
          items={["nessuna", "cliente"]}
          onChange={(value) => options.set("rows", value)}
          name={(value) => t(`atlante.sfera.rows.${value}`)}
        />
        <span className="flex flex-wrap items-center gap-3">
          <AtlanteQuickFilters options={options} issues={data.issues} person={false} delivery={false} />
          <span className="whitespace-nowrap" data-atlante="board-show-coming">
            <Checkbox
              label={t("atlante.your_work.show_coming")}
              checked={yourWorkOptions.showComing}
              onCheckedChange={(value) => yourWorkOptions.setShowComing(value === true)}
            />
          </span>
        </span>
      </div>
      <div className="flex-1 overflow-auto px-6 pb-10">
        <AtlanteMomentBoard
          options={options}
          rows={rowsOf(issues, rows, data.today)}
          plain={rows === "nessuna"}
          width={196}
          showDone={yourWorkOptions.showDone}
          onOpen={(issue) => setPeekIssue({ workspaceSlug, projectId: issue.project_id ?? "", issueId: issue.id })}
          renderCard={(issue) => (
            <AtlanteKanbanCard
              issue={issue}
              updateIssue={undefined}
              isReadOnly
              showPhase
              muted={issue.atlante_part !== "adesso"}
              note={issue.atlante_part !== "adesso" ? <PartNote issue={issue} today={data.today} /> : undefined}
            />
          )}
        />
      </div>
    </div>
  );
});
