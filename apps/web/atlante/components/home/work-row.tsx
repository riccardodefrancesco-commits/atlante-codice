/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ButtonAvatars } from "@/components/dropdowns/member/avatar";
import { AtlanteUrgencyBadge } from "@/atlante/components/phases/urgency-select";
import { ClientSquare, DueChip, PhaseChip } from "@/atlante/components/home/shared";
import type { TPendingPass } from "@/atlante/components/home/use-pending-passes";
import { clientAndProject, doneTime } from "@/atlante/home";
import type { TAtlanteWorkRow } from "@/atlante/types";
import { adKey } from "@/atlante/text";

type Props = {
  row: TAtlanteWorkRow;
  /** Passed on a moment ago: green while the notice with Annulla is there. */
  pending?: TPendingPass;
  /** "Del team": the executor's face in place of the circle, nobody says "ho finito" for someone else. */
  team?: boolean;
  onOpen: (row: TAtlanteWorkRow) => void;
  onPass: (row: TAtlanteWorkRow) => void;
};

/** The green circle with the white tick of a part finished. */
export function DoneCircle() {
  return (
    <span className="flex size-[18px] shrink-0 items-center justify-center rounded-full bg-success-primary text-on-color">
      <TickOutline width={11} height={11} />
    </span>
  );
}

/** The circle "ho finito": it passes the task on as "Passa a" in the sheet, off with the reason when the phase is
 * not finished. Who has to look at a work, or a phase of the client, opens the task instead. */
export function DoneButton({ row, onOpen, onPass }: Props) {
  const { t } = useTranslation();
  const pass = row.pass;
  if (row.part === "adesso" && pass && !pass.enabled)
    return (
      <Tooltip label={pass.reason ?? ""}>
        <span
          className="size-[18px] shrink-0 rounded-full border-[1.5px] border-dashed border-strong-1 opacity-60"
          aria-label={pass.reason ?? undefined}
          data-atlante="done-circle-off"
        />
      </Tooltip>
    );
  const passes = row.part === "adesso" && !!pass;
  return (
    <button
      type="button"
      className="size-[18px] shrink-0 rounded-full border-[1.5px] border-strong-1 hover:border-accent-strong hover:bg-accent-subtle"
      aria-label={
        passes ? t(adKey("atlante.home.done_aria", pass.name), { phase: pass.name }) : t("atlante.home.open_aria")
      }
      data-atlante={passes ? "done-circle" : "open-circle"}
      onClick={(event) => {
        event.stopPropagation();
        if (passes) onPass(row);
        else onOpen(row);
      }}
    />
  );
}

/** A row of "Da fare" (52 px): the circle, the title, under it the client and the project with the note; on the
 * right at most three labels: Urgente (only if it is), the phase, the delivery. No code, no Plane labels. */
export const AtlanteWorkRow = observer(function AtlanteWorkRow(props: Props) {
  const { row, pending, team = false, onOpen } = props;
  const { t } = useTranslation();
  const done = row.part === "fatta" || !!pending;
  const doneAt = pending ? pending.at : row.done_at;
  const urgent = row.priority === "urgent";
  const note = row.note ? <span className="text-warning-primary"> · {row.note}</span> : null;

  return (
    <div
      className="flex min-h-[52px] items-center gap-2.5 px-3.5 py-2 hover:bg-layer-transparent-hover"
      data-atlante="work-row"
      data-part={pending ? "fatta" : row.part}
    >
      {done ? (
        <DoneCircle />
      ) : team ? (
        <span className="flex size-5 shrink-0 items-center justify-center">
          <ButtonAvatars showTooltip userIds={row.executor_ids} size="sm" />
        </span>
      ) : (
        <DoneButton {...props} />
      )}
      {/* The rest of the row opens the task. */}
      <button type="button" className="flex min-w-0 flex-1 items-center gap-2.5 text-left" onClick={() => onOpen(row)}>
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className={cn("truncate text-body-sm-medium", done ? "text-tertiary" : "text-primary")}>
            {row.title}
          </span>
          <span className="flex min-w-0 items-center gap-1.5 text-caption-md-regular text-tertiary">
            <ClientSquare color={row.client?.color} />
            <span className="truncate">
              {clientAndProject(row)}
              {!done && note}
            </span>
          </span>
          {/* On the phone the labels go under the title. */}
          <span className="flex flex-wrap items-center gap-1.5 md:hidden">
            {done ? (
              <PhaseChip phase={row.phase} />
            ) : (
              <>
                {urgent && <AtlanteUrgencyBadge priority="urgent" short />}
                <PhaseChip phase={row.phase} />
                <DueChip due={row.due} late={row.late} />
              </>
            )}
          </span>
        </span>
        <span className="ml-auto hidden shrink-0 items-center gap-2 md:flex">
          {done ? (
            <>
              <span className="text-caption-md-regular text-tertiary">
                {!pending && row.done_by
                  ? t("atlante.home.done_at_by", { time: doneTime(doneAt), name: row.done_by })
                  : t("atlante.home.done_at", { time: doneTime(doneAt) })}
              </span>
              <PhaseChip phase={pending ? { ...row.phase, name: pending.next } : row.phase} />
            </>
          ) : (
            <>
              {urgent && <AtlanteUrgencyBadge priority="urgent" short />}
              <PhaseChip phase={row.phase} />
              <DueChip due={row.due} late={row.late} />
            </>
          )}
        </span>
      </button>
    </div>
  );
});
