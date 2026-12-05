/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  ApproverOutline,
  ArrowNarrowRightOutline,
  AssigneeOutline,
  HistoryOutline,
  InboxOutline,
  MembersOutline,
  ProjectsOutline,
  SearchOutline,
} from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { IssueService } from "@/services/issue/issue.service";
import { ClientCode, ClientSquare, HomePanel, Sentence } from "@/atlante/components/home/shared";
import { accountSettingsPath } from "@/atlante/home";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";
import { atlanteHomeService } from "@/atlante/services/home.service";
import type { TAtlanteAssignPerson, TAtlanteHome, TAtlanteHomeAsk, TAtlanteWorkRow } from "@/atlante/types";
import { adKey } from "@/atlante/text";

const issueService = new IssueService();
const FULL_DAY = 3;

type TOpen = (projectId: string, issueId: string) => void;

function PersonFace(props: { id?: string; name: string; avatarUrl?: string | null; size?: "sm" | "md" }) {
  return <AtlantePersonAvatar id={props.id} name={props.name} avatarUrl={props.avatarUrl} size={props.size ?? "sm"} />;
}

/** "Ti chiedono": task given to you, corrections, your name with @, from the working day before. */
export const AtlanteAsksPanel = observer(function AtlanteAsksPanel(props: {
  panel: NonNullable<TAtlanteHome["ti_chiedono"]>;
  onOpen: (ask: TAtlanteHomeAsk) => void;
  openAll: () => void;
}) {
  const { panel, onOpen, openAll } = props;
  const { t } = useTranslation();
  return (
    <HomePanel
      icon={<InboxOutline width={16} height={16} />}
      title={t("atlante.home.asks.title")}
      count={panel.count}
      subtitle={t("atlante.home.asks.subtitle", { since: panel.since })}
      footer={{ label: t("atlante.home.asks.all"), onClick: openAll }}
      testId="panel-ti-chiedono"
    >
      {panel.rows.length === 0 ? (
        <div className="px-3.5 py-3 text-body-sm-regular text-placeholder">
          {t("atlante.home.asks.empty", { since: panel.since })}
        </div>
      ) : (
        panel.rows.map((ask) => (
          <button
            key={ask.id}
            type="button"
            className="flex gap-2.5 px-3.5 py-2.5 text-left hover:bg-layer-transparent-hover"
            onClick={() => onOpen(ask)}
          >
            {ask.actor ? (
              <PersonFace id={ask.actor.id} name={ask.actor.name} avatarUrl={ask.actor.avatar_url} />
            ) : (
              <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-info-subtle text-info-primary">
                {ask.client_actor ? <HistoryOutline width={12} height={12} /> : <InboxOutline width={12} height={12} />}
              </span>
            )}
            <span className="flex min-w-0 flex-1 flex-col gap-1">
              <Sentence
                pieces={ask.text.map(([text, style]) => [text, style === "b" ? "b" : null])}
                className="text-body-xs-regular text-secondary [&_b]:font-medium"
              />
              <span className="flex items-center gap-1.5 text-caption-md-regular whitespace-nowrap text-tertiary">
                <ClientCode client={ask.client} />
                {ask.when}
              </span>
            </span>
          </button>
        ))
      )}
    </HomePanel>
  );
});

/** "I tuoi progetti": where you execute at least one open task; the click opens the board with yours only. */
export function AtlanteProjectsPanel(props: {
  projects: NonNullable<TAtlanteHome["tuoi_progetti"]>;
  openProject: (projectId: string) => void;
}) {
  const { projects, openProject } = props;
  const { t } = useTranslation();
  if (!projects.length) return null;
  return (
    <HomePanel
      icon={<ProjectsOutline width={16} height={16} />}
      title={t("atlante.home.projects.title")}
      subtitle={t("atlante.home.projects.subtitle")}
      testId="panel-tuoi-progetti"
    >
      {projects.map((project) => {
        const name =
          project.full_name ?? (project.client?.name ? `${project.client.name} · ${project.name}` : project.name);
        return (
          <button
            key={project.project_id}
            type="button"
            className="flex items-center gap-2.5 px-3.5 py-2.5 text-left text-body-xs-regular hover:bg-layer-transparent-hover"
            onClick={() => openProject(project.project_id)}
          >
            <ClientSquare color={project.client?.color} />
            {/* A long name ends with the dots: whole passing over it (Rick's test of the pezzo 5). */}
            <Tooltip label={name} side="top">
              <span className="min-w-0 flex-1 truncate font-medium text-primary">{name}</span>
            </Tooltip>
            <span className="text-caption-md-regular text-tertiary">
              {t(project.count === 1 ? "atlante.home.projects.one" : "atlante.home.projects.many", {
                count: project.count,
              })}
            </span>
            <ArrowNarrowRightOutline width={14} height={14} className="text-tertiary" />
          </button>
        );
      })}
    </HomePanel>
  );
}

function AssignOption({
  person,
  onChoose,
}: {
  person: TAtlanteAssignPerson;
  onChoose: (person: TAtlanteAssignPerson) => void;
}) {
  return (
    <button
      type="button"
      className="flex w-full items-start gap-2 rounded-md px-2 py-1.5 text-left hover:bg-layer-transparent-hover"
      onClick={() => onChoose(person)}
      data-atlante="assign-person"
    >
      <PersonFace id={person.id} name={person.name} avatarUrl={person.avatar_url} />
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-body-xs-medium text-primary">{person.name}</span>
        <span className={cn("text-caption-md-regular", person.full ? "text-warning-primary" : "text-tertiary")}>
          {person.detail}
        </span>
      </span>
    </button>
  );
}

/** "Assegna": the people who do that work, the freest first (regole_home). */
function AssignMenu(props: { workspaceSlug: string; row: TAtlanteWorkRow; onAssigned: () => void }) {
  const { workspaceSlug, row, onAssigned } = props;
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [everybody, setEverybody] = useState(false);
  const { data: menu } = useSWR(open ? `ATLANTE_ASSIGN_${row.id}` : null, () =>
    atlanteHomeService.getAssignMenu(workspaceSlug, row.id)
  );
  const query = search.trim().toLocaleLowerCase("it");
  const people = (everybody || query ? menu?.everybody : menu?.candidates) ?? [];
  const shown = people.filter((person) => !query || person.name.toLocaleLowerCase("it").includes(query));

  const choose = async (person: TAtlanteAssignPerson) => {
    setOpen(false);
    try {
      await issueService.patchIssue(workspaceSlug, row.project_id, row.id, { assignee_ids: [person.id] });
      setToast({
        type: "success",
        title: t(adKey("atlante.home.assign.done", person.name), { name: person.name, title: row.title }),
      });
      onAssigned();
    } catch {
      setToast({ type: "error", title: t("atlante.home.assign.error") });
    }
  };

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={<Button variant="secondary" size="sm" stretch="auto" label={t("atlante.home.assign.button")} />}
      />
      <PopoverContent variant="rich" side="bottom" align="end">
        <PopoverBody>
          <div className="flex w-[330px] flex-col gap-1" data-atlante="assign-menu">
            <div className="flex flex-col gap-1 px-2 pt-1 pb-1.5">
              <span className="text-body-xs-semibold text-primary">
                {t("atlante.home.assign.title", { title: row.title })}
              </span>
              {menu?.due_text && <span className="text-caption-md-regular text-tertiary">{menu.due_text}</span>}
            </div>
            <label className="mx-1 mb-1 flex h-7 items-center gap-1.5 rounded-md border border-subtle px-2 text-body-xs-regular">
              <SearchOutline width={14} height={14} className="text-placeholder" />
              <input
                className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-placeholder"
                placeholder={t("atlante.home.assign.search")}
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>
            {!everybody && !query && menu && (
              <span className="px-2 pb-0.5 text-caption-md-semibold text-tertiary">
                {t("atlante.home.assign.who", { work: menu.work })}
              </span>
            )}
            {shown.map((person) => (
              <AssignOption key={person.id} person={person} onChoose={(chosen) => void choose(chosen)} />
            ))}
            {menu && !shown.length && (
              <span className="px-2 py-1.5 text-caption-md-regular text-placeholder">
                {t("atlante.home.assign.nobody")}
              </span>
            )}
            {!everybody && !query && (
              <>
                <span className="my-1 border-t border-subtle" />
                <button
                  type="button"
                  className="flex items-center gap-2 rounded-md px-2 py-1.5 text-left text-body-xs-regular text-secondary hover:bg-layer-transparent-hover"
                  onClick={() => setEverybody(true)}
                >
                  <MembersOutline width={14} height={14} />
                  {t("atlante.home.assign.everybody")}
                  <ArrowNarrowRightOutline width={14} height={14} className="ml-auto text-tertiary" />
                </button>
              </>
            )}
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}

/** "Da assegnare": the tasks in a phase where the project has nobody (table 14). */
export function AtlanteToAssignPanel(props: {
  workspaceSlug: string;
  rows: TAtlanteWorkRow[];
  onOpen: TOpen;
  onAssigned: () => void;
}) {
  const { workspaceSlug, rows, onOpen, onAssigned } = props;
  const { t } = useTranslation();
  if (!rows.length) return null;
  return (
    <HomePanel
      icon={<AssigneeOutline width={16} height={16} className="text-warning-primary" />}
      title={t("atlante.home.to_assign.title")}
      count={rows.length}
      subtitle={t("atlante.home.to_assign.subtitle")}
      testId="panel-da-assegnare"
    >
      {rows.map((row) => (
        <div key={row.id} className="flex items-center gap-2.5 px-3.5 py-2.5 text-body-xs-regular">
          <span className="size-5 shrink-0 rounded-full border border-dashed border-strong-1" />
          <button
            type="button"
            className="flex min-w-0 flex-1 flex-col gap-0.5 text-left"
            onClick={() => onOpen(row.project_id, row.id)}
          >
            <span className="truncate font-medium text-primary">{row.title}</span>
            <span className="truncate text-caption-md-regular text-tertiary">
              {t("atlante.home.to_assign.line", {
                phase: row.phase.name,
                urgency: row.urgency_label ?? row.urgency,
                role: row.missing ?? "",
              })}
            </span>
          </button>
          <ClientCode client={row.client} />
          <AssignMenu workspaceSlug={workspaceSlug} row={row} onAssigned={onAssigned} />
        </div>
      ))}
    </HomePanel>
  );
}

const WITHOUT_ACCOUNT_SHOWN = 5;

/** "Progetti senza Account" (table 14; Rick, 10 November, second round): the projects that have open tasks nobody
 * follows, for who coordinates. One row for each project, with how many tasks it has and the link to where its
 * Account is chosen (the settings of the project, where the yellow notice already is). Five rows, then "e altri N"
 * opens the rest. A small box in the style of the other panels; empty, it is not there. */
export function AtlanteProjectsWithoutAccountPanel(props: {
  workspaceSlug: string;
  panel: NonNullable<TAtlanteHome["progetti_senza_account"]>;
}) {
  const { workspaceSlug, panel } = props;
  const { t } = useTranslation();
  const [all, setAll] = useState(false);
  if (!panel.rows.length) return null;
  const rows = all ? panel.rows : panel.rows.slice(0, WITHOUT_ACCOUNT_SHOWN);
  const more = panel.rows.length - rows.length;
  return (
    <HomePanel
      icon={<MembersOutline width={16} height={16} className="text-warning-primary" />}
      title={t("atlante.home.without_account.title")}
      count={panel.count}
      subtitle={t("atlante.home.without_account.subtitle")}
      testId="panel-progetti-senza-account"
    >
      {rows.map((row) => (
        <div
          key={row.project_id}
          className="flex items-start gap-2.5 px-3.5 py-2.5 text-body-xs-regular md:items-center"
        >
          <ClientCode client={row.client} />
          {/* Rick, 11 November: on a phone the link sits under the name of the project, which keeps the whole row
              (at 390 px the link took half of it and the name was cut); from 768 px it is on the right, as before. */}
          <span
            className="flex min-w-0 flex-1 flex-col gap-1 md:flex-row md:items-center md:gap-2.5"
            data-atlante="senza-account-riga"
          >
            <span className="flex min-w-0 flex-1 flex-col gap-0.5">
              <span className="font-medium text-primary md:truncate">{row.name}</span>
              <span className="text-caption-md-regular text-tertiary">
                {t("atlante.home.without_account.tasks", { count: row.tasks })}
              </span>
            </span>
            <Link
              href={accountSettingsPath(workspaceSlug, row.project_id)}
              className="shrink-0 self-start text-caption-md-medium text-accent-primary hover:underline md:self-auto"
              data-atlante="scegli-account"
            >
              {t("atlante.home.without_account.choose")}
            </Link>
          </span>
        </div>
      ))}
      {more > 0 && (
        <button
          type="button"
          className="px-3.5 py-2 text-left text-caption-md-medium text-accent-primary hover:bg-layer-transparent-hover"
          onClick={() => setAll(true)}
          data-atlante="senza-account-altri"
        >
          {t("atlante.home.without_account.more", { count: more })}
        </button>
      )}
    </HomePanel>
  );
}

/** "Approvazioni dei clienti in attesa" (table 15). */
export function AtlanteApprovalsPanel(props: { rows: NonNullable<TAtlanteHome["approvazioni"]>; onOpen: TOpen }) {
  const { rows, onOpen } = props;
  const { t } = useTranslation();
  if (!rows.length) return null;
  return (
    <HomePanel
      icon={<ApproverOutline width={16} height={16} />}
      title={t("atlante.home.approvals.title")}
      count={rows.length}
      subtitle={t("atlante.home.approvals.subtitle")}
      testId="panel-approvazioni"
    >
      {rows.map((row) => (
        <button
          key={row.id}
          type="button"
          className="flex items-center gap-2.5 px-3.5 py-2.5 text-left text-body-xs-regular hover:bg-layer-transparent-hover"
          onClick={() => onOpen(row.project_id, row.id)}
        >
          <ClientCode client={row.client} />
          <span className="flex min-w-0 flex-1 flex-col gap-0.5">
            <span className="truncate font-medium text-primary">{row.title}</span>
            <span
              className={cn(
                "text-caption-md-regular",
                row.tone === "warning" ? "text-warning-primary" : "text-tertiary"
              )}
            >
              {row.status}
            </span>
          </span>
        </button>
      ))}
    </HomePanel>
  );
}

/** "Stato dei tuoi progetti": open tasks, late ones, this week's deliveries done. */
export function AtlanteProjectsStatePanel(props: {
  rows: NonNullable<TAtlanteHome["stato_progetti"]>;
  openProject: (projectId: string) => void;
}) {
  const { rows, openProject } = props;
  const { t } = useTranslation();
  if (!rows.length) return null;
  return (
    <HomePanel
      icon={<ProjectsOutline width={16} height={16} />}
      title={t("atlante.home.state.title")}
      count={rows.length}
      subtitle={t("atlante.home.state.subtitle")}
      testId="panel-stato-progetti"
    >
      {rows.map((row) => (
        <button
          key={row.project_id}
          type="button"
          className="flex items-center gap-2.5 px-3.5 py-2.5 text-left text-body-xs-regular hover:bg-layer-transparent-hover"
          onClick={() => openProject(row.project_id)}
        >
          <ClientCode client={row.client} />
          <span className="flex min-w-0 flex-1 flex-col gap-0.5">
            <span className="truncate font-medium text-primary">{row.name}</span>
            <span className="text-caption-md-regular text-tertiary">
              {row.open === 1
                ? t("atlante.home.state.open_one")
                : t("atlante.home.state.open_many", { count: row.open })}{" "}
              ·{" "}
              {row.late ? (
                <span className="text-danger-primary">{t("atlante.home.late_count", { count: row.late })}</span>
              ) : (
                t("atlante.home.state.on_time")
              )}
            </span>
          </span>
          <span className="flex shrink-0 flex-col items-end gap-1">
            <span className="text-caption-md-regular text-secondary">
              {t("atlante.home.state.done", { done: row.done, total: row.total })}
            </span>
            <span className="inline-flex h-1.5 w-14 overflow-hidden rounded-full bg-layer-3">
              <span
                className="bg-success-primary"
                style={{ width: `${row.total ? Math.round((100 * row.done) / row.total) : 0}%` }}
              />
            </span>
          </span>
        </button>
      ))}
    </HomePanel>
  );
}

function FreeBox(props: {
  box: NonNullable<TAtlanteHome["chi_libero"]>["people"][number]["boxes"][number];
  onOpen: TOpen;
}) {
  const { box, onOpen } = props;
  const { t } = useTranslation();
  const label = box.shooting ? t("atlante.home.free.shooting_letter") : box.count ? String(box.count) : "";
  const cell = (
    <span
      className={cn(
        "flex h-6 w-[30px] items-center justify-center rounded-[5px] text-caption-md-medium",
        box.full
          ? "bg-warning-subtle text-warning-primary"
          : box.count
            ? "bg-layer-1 text-secondary"
            : "border border-dashed border-subtle-1 text-placeholder"
      )}
      data-atlante="free-box"
      data-full={box.full}
    >
      {label}
    </span>
  );
  const tip = box.shooting ? t("atlante.home.free.shooting", { title: box.shooting }) : null;
  if (!box.tasks.length) return tip ? <Tooltip label={tip}>{cell}</Tooltip> : cell;
  return (
    <Popover>
      <PopoverTrigger render={<button type="button" aria-label={tip ?? label} />}>
        {tip ? <Tooltip label={tip}>{cell}</Tooltip> : cell}
      </PopoverTrigger>
      <PopoverContent variant="rich" side="bottom" align="center">
        <PopoverBody>
          <div className="flex w-60 flex-col">
            {box.tasks.map((task) => (
              <button
                key={task.id}
                type="button"
                className="flex items-center gap-2 rounded-md px-2 py-1.5 text-left text-body-xs-regular hover:bg-layer-transparent-hover"
                onClick={() => onOpen(task.project_id, task.id)}
              >
                <span className="font-mono text-caption-md-regular text-tertiary">{task.code}</span>
                <span className="truncate text-primary">{task.title}</span>
              </button>
            ))}
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
}

/** "Chi è libero questa settimana": deliveries of every person each day, the freest first. */
export function AtlanteFreePanel(props: {
  panel: NonNullable<TAtlanteHome["chi_libero"]>;
  onOpen: TOpen;
  openTeam: () => void;
}) {
  const { panel, onOpen, openTeam } = props;
  const { t } = useTranslation();
  return (
    <HomePanel
      icon={<MembersOutline width={16} height={16} />}
      title={t("atlante.home.free.title")}
      subtitle={t("atlante.home.free.subtitle")}
      footer={{ label: t("atlante.home.free.team"), onClick: openTeam }}
      testId="panel-chi-libero"
    >
      {/* The grid and its legend in one block: no line between them (prova di Rick: the legend was cut). */}
      <div className="flex flex-col">
        <div className="grid grid-cols-[minmax(0,1fr)_repeat(5,30px)] items-center gap-x-1.5 gap-y-2 px-3.5 pt-2.5 pb-1">
          <span />
          {panel.days.map((day) => (
            <span key={day.date} className="flex flex-col items-center gap-0.5 text-caption-sm-regular text-tertiary">
              {day.short}
              <span
                className={cn(
                  "inline-flex h-5 min-w-5 items-center justify-center rounded-full text-caption-md-semibold",
                  day.today ? "bg-accent-primary text-on-color" : day.past ? "text-tertiary" : "text-primary"
                )}
              >
                {day.number}
              </span>
            </span>
          ))}
          {panel.people.map((person) => (
            <div key={person.id} className="contents">
              <span className="flex min-w-0 items-center gap-2">
                <PersonFace id={person.id} name={person.name} avatarUrl={person.avatar_url} />
                <span className="flex min-w-0 flex-col">
                  <span className="truncate text-body-xs-regular text-primary">{person.name}</span>
                  {person.work && <span className="truncate text-caption-sm-regular text-tertiary">{person.work}</span>}
                </span>
              </span>
              {person.boxes.map((box) => (
                <FreeBox key={box.date} box={box} onOpen={onOpen} />
              ))}
            </div>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-x-3.5 gap-y-1.5 px-3.5 pt-2 pb-3 text-caption-sm-regular text-tertiary">
          <span className="inline-flex items-center gap-1.5">
            <i className="inline-block h-3.5 w-4 rounded-[3px] border border-dashed border-strong-1" />
            {t("atlante.home.free.legend_free")}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <i className="inline-flex h-3.5 w-4 items-center justify-center rounded-[3px] bg-layer-1 text-[10px] font-semibold text-secondary not-italic">
              2
            </i>
            {t("atlante.home.free.legend_some")}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <i className="inline-flex h-3.5 w-4 items-center justify-center rounded-[3px] bg-warning-subtle text-[10px] font-semibold text-warning-primary not-italic">
              {FULL_DAY}
            </i>
            {t("atlante.home.free.legend_full")}
          </span>
        </div>
      </div>
    </HomePanel>
  );
}
