/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef, useState } from "react";
import { draggable } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { observer } from "mobx-react";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { DueDateOutline, HourglassOutline, TickOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { ClientCode } from "@/atlante/components/home/shared";
import type { TCalendarShown } from "@/atlante/calendar-options";
import type { TAtlanteCalendarEntry } from "@/atlante/types";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";

type Props = {
  entry: TAtlanteCalendarEntry;
  shown: TCalendarShown[];
  /** It can be dragged to another day: the person's own, to do (not on the way, not done). */
  draggable: boolean;
  onOpen: (entry: TAtlanteCalendarEntry) => void;
  /** On the phone: taller, the whole title. */
  phone?: boolean;
};

/** Who works on the task now: their photo, as Plane's people (calendar of the project). */
const Executor = observer(function Executor({ ids }: { ids: string[] }) {
  const { getUserDetails } = useMember();
  const person = ids.length ? getUserDetails(ids[0]) : undefined;
  if (!person) return null;
  return (
    <span className="flex shrink-0" data-atlante="calendar-person">
      <AtlantePersonAvatar id={ids[0]} />
    </span>
  );
});

/** The box that opens passing over a task on the way: who works on it before the person (gen10.py). */
function BeforeYou({ entry }: { entry: TAtlanteCalendarEntry }) {
  const before = entry.before;
  if (!before) return null;
  return (
    <div className="flex w-[300px] flex-col gap-2 p-1" data-atlante="calendar-before">
      <span className="flex items-center gap-2">
        <ClientCode client={entry.client} />
        <span className="truncate text-caption-md-regular text-tertiary">
          {entry.code}
          {before.cover_of ? ` · copertina di ${before.cover_of}` : ""}
        </span>
      </span>
      <span className="text-body-sm-semibold text-primary">{entry.title}</span>
      <span className="flex items-center gap-2 text-body-xs-regular text-secondary">
        <HourglassOutline width={14} height={14} className="shrink-0 text-tertiary" />
        {before.after}
      </span>
      {before.people.length > 0 && (
        <span className="flex flex-wrap items-center gap-x-1 text-body-xs-regular text-secondary">
          <Executor ids={entry.executor_ids} />
          <span>
            {before.people.join(", ")} · {before.phase}
          </span>
          {before.late && <span className="text-danger-primary">· {before.late}</span>}
        </span>
      )}
      {before.dates && (
        <span className="flex items-center gap-2 text-body-xs-regular text-secondary">
          <DueDateOutline width={14} height={14} className="shrink-0 text-tertiary" />
          {before.dates}
        </span>
      )}
    </div>
  );
}

/** A task in a day, as the block of Plane's calendar (issue-block.tsx): the line in the color of the phase, then
 * the client's code (or the photo of who works on it, in the project) and the title. Late: red title. Done: green
 * tick and grey title. On the way: dashed border, hourglass and grey. */
export const AtlanteCalendarBlock = observer(function AtlanteCalendarBlock(props: Props) {
  const { entry, shown, onOpen, phone = false } = props;
  const { t } = useTranslation();
  const ref = useRef<HTMLButtonElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const done = entry.state === "fatta";
  const coming = entry.state === "arrivo";
  const late = entry.state === "rit";
  const canDrag = props.draggable && !done && !coming;

  useEffect(() => {
    const element = ref.current;
    if (!element || !canDrag) return undefined;
    return draggable({
      element,
      getInitialData: () => ({ atlanteCalendar: true, id: entry.id }),
      onDragStart: () => setDragging(true),
      onDrop: () => setDragging(false),
    });
  }, [canDrag, entry.id]);

  const block = (
    <button
      ref={ref}
      type="button"
      onClick={() => onOpen(entry)}
      className={cn(
        "flex w-full min-w-0 items-center gap-1.5 rounded-sm border border-subtle pr-1.5 pl-1 text-left text-12 text-primary",
        phone ? "h-9" : "h-[30px]",
        {
          "bg-surface-1 hover:border-subtle-1 hover:bg-surface-2": !done && !coming,
          "bg-transparent": done || coming,
          "border-dashed border-strong-1": coming,
          "border-accent-strong bg-surface-2 shadow-raised-200": dragging,
          "cursor-grab": canDrag,
        }
      )}
      data-atlante="calendar-block"
      data-state={entry.state || "da-fare"}
    >
      {shown.includes("fase") && (
        <span
          className={cn("my-[5px] w-0.5 shrink-0 self-stretch rounded-sm", {
            "bg-success-primary": done,
            "bg-strong": coming,
          })}
          style={done || coming ? undefined : { backgroundColor: entry.phase.color }}
        />
      )}
      {done && (
        <span className="flex size-[13px] shrink-0 items-center justify-center rounded-full bg-success-primary text-on-color">
          <TickOutline width={9} height={9} />
        </span>
      )}
      {coming && <HourglassOutline width={13} height={13} className="shrink-0 text-tertiary" />}
      {shown.includes("cliente") && <ClientCode client={entry.client} size="sm" />}
      {shown.includes("persona") && <Executor ids={entry.executor_ids} />}
      {shown.includes("codice") && <span className="shrink-0 text-caption-sm-regular text-tertiary">{entry.code}</span>}
      <span
        className={cn("min-w-0 flex-1 truncate", {
          "text-danger-primary": late,
          "text-tertiary": done || coming,
        })}
      >
        {entry.title}
      </span>
      {shown.includes("progetto") && (
        <span className="shrink-0 truncate text-caption-sm-regular text-tertiary">{entry.project_name}</span>
      )}
      {shown.includes("urgente") && entry.priority === "urgent" && !done && (
        <span className="shrink-0 rounded-sm bg-danger-subtle px-1 text-caption-sm-medium text-danger-primary">
          {t("atlante.calendar.urgent")}
        </span>
      )}
    </button>
  );

  if (!coming || !entry.before || phone) return block;
  return (
    <Popover>
      <PopoverTrigger openOnHover delay={150} nativeButton={false} render={<div className="w-full min-w-0" />}>
        {block}
      </PopoverTrigger>
      <PopoverContent side="bottom" align="start" sideOffset={6}>
        <BeforeYou entry={entry} />
      </PopoverContent>
    </Popover>
  );
});
