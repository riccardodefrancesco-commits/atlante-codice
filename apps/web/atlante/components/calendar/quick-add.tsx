/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef, useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { AddOutline, ChevronDownOutline } from "@makeplane/propel/icons";
import { useOutsideClickDetector } from "@plane/hooks";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useProject } from "@/hooks/store/use-project";
import { ClientCode } from "@/atlante/components/home/shared";
import { useAtlanteClient, useAtlanteClientsLoader } from "@/atlante/hooks/use-atlante-client";

type Props = {
  /** The projects the task can go in: the person's ones in Il tuo lavoro, the project itself in its calendar. */
  projectIds: string[];
  /** The project chosen at the start: the last one used. */
  firstProject: string | null;
  onCreate: (title: string, projectId: string) => Promise<void>;
  /** On the phone it is always there, under the list of the day; elsewhere passing over the day. */
  always?: boolean;
};

/** The client's code of a project, as on the tasks. */
const ProjectClient = observer(function ProjectClient({ projectId }: { projectId: string }) {
  useAtlanteClientsLoader();
  const { getClientById, getProjectClientId } = useAtlanteClient();
  const client = getClientById(getProjectClientId(projectId));
  return client ? <ClientCode client={client} size="sm" /> : null;
});

/** "Nuova task" at the bottom of a day, as in Plane's calendar (gen10.py): the title, the project (the last one
 * used at the start), Invio. In the month and the week its place is always kept, as tall as the open box: passing
 * over a day or opening the box moves nothing (Rick, 30 October). A click outside or Esc closes it; after Invio it
 * stays open for the next one. */
export const AtlanteCalendarQuickAdd = observer(function AtlanteCalendarQuickAdd(props: Props) {
  const { projectIds, firstProject, onCreate, always = false } = props;
  const { t } = useTranslation();
  const { getPartialProjectById } = useProject();
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [saving, setSaving] = useState(false);
  const [chosen, setChosen] = useState<string | null>(null);
  const boxRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const close = () => {
    setOpen(false);
    setTitle("");
  };
  // The menu of the projects opens outside the box: Plane's detector leaves its clicks alone.
  useOutsideClickDetector(boxRef, close, false, open);
  const projectId =
    chosen ?? (firstProject && projectIds.includes(firstProject) ? firstProject : (projectIds[0] ?? null));
  if (!projectId) return null;

  const submit = async () => {
    if (!title.trim() || saving) return;
    setSaving(true);
    try {
      await onCreate(title.trim(), projectId);
      setTitle("");
    } finally {
      setSaving(false);
      inputRef.current?.focus();
    }
  };

  // The place of the box: kept in the month and the week, only on the phone it is as tall as what it shows.
  const slot = (child: ReactNode) =>
    always ? (
      child
    ) : (
      <div className="h-[58px] shrink-0" data-atlante="calendar-new-slot">
        {child}
      </div>
    );

  if (!open)
    return slot(
      <button
        type="button"
        onClick={() => setOpen(true)}
        className={cn(
          "flex w-fit items-center gap-1 px-1.5 py-0.5 text-caption-sm-regular text-tertiary hover:text-secondary",
          !always && "invisible group-hover/day:visible focus-visible:visible"
        )}
        data-atlante="calendar-new"
      >
        <AddOutline width={12} height={12} />
        {t("atlante.calendar.new_task")}
      </button>
    );

  const project = getPartialProjectById(projectId);
  return slot(
    <div
      ref={boxRef}
      className="flex flex-col gap-1.5 rounded-md border border-accent-strong bg-surface-1 p-1.5 shadow-raised-200"
      data-atlante="calendar-new-form"
    >
      <input
        ref={inputRef}
        // oxlint-disable-next-line jsx_a11y/no-autofocus
        autoFocus
        value={title}
        readOnly={saving}
        onChange={(event) => setTitle(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") void submit();
          if (event.key === "Escape") close();
        }}
        placeholder={t("atlante.calendar.new_task_title")}
        className="w-full bg-transparent text-12 text-primary outline-none placeholder:text-placeholder"
        aria-label={t("atlante.calendar.new_task_title")}
      />
      <span className="flex items-center justify-between gap-1.5">
        {projectIds.length > 1 ? (
          <Menu>
            <MenuTrigger
              render={
                <button
                  type="button"
                  className="flex min-w-0 items-center gap-1 text-caption-sm-regular text-tertiary"
                  onMouseDown={(event) => event.preventDefault()}
                />
              }
            >
              <ProjectClient projectId={projectId} />
              <span className="truncate">{project?.name}</span>
              <ChevronDownOutline width={12} height={12} className="shrink-0" />
            </MenuTrigger>
            <MenuContent side="bottom" align="start">
              {projectIds.map((id) => (
                <MenuItem
                  key={id}
                  label={getPartialProjectById(id)?.name ?? ""}
                  selected={id === projectId}
                  onClick={() => setChosen(id)}
                />
              ))}
            </MenuContent>
          </Menu>
        ) : (
          <span className="flex min-w-0 items-center gap-1 text-caption-sm-regular text-tertiary">
            <ProjectClient projectId={projectId} />
            <span className="truncate">{project?.name}</span>
          </span>
        )}
        <span className="shrink-0 text-caption-sm-regular text-tertiary">{t("atlante.calendar.enter")}</span>
      </span>
    </div>
  );
});
