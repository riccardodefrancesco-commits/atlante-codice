/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import { Eye, MessageSquare } from "lucide-react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR, { mutate as mutateGlobal } from "swr";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { it as italian } from "date-fns/locale";
import { Calendar } from "@makeplane/propel/components/calendar";
import { Menu, MenuContent, MenuGroup, MenuItem, MenuLabel, MenuTrigger } from "@makeplane/propel/components/menu";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import {
  ArchiveOutline,
  ClockOutline,
  DueDateOutline,
  FilterOutline,
  HistoryOutline,
  InboxOutline,
  MembersOutline,
  MoreHorizontalOutline,
  OverdueOutline,
  RestoreOutline,
  TickCircleOutline,
  TickOutline,
  UserOutline,
} from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useIssueDetail } from "@/hooks/store/use-issue-detail";
import { useWorkspaceNotifications } from "@/hooks/store/notifications";
import { useUserProfile } from "@/hooks/store/user";
import useSize from "@/hooks/use-window-size";
import workspaceNotificationService from "@/services/workspace-notification.service";
import { ClientCodeChip } from "@/atlante/components/client-badge";
import { AtlanteClientIcon } from "@/atlante/components/client-icon";
import { useAtlanteClient, useAtlanteClientsLoader } from "@/atlante/hooks/use-atlante-client";
import { noticeGroups, othersByKind, snoozeDate, unreadOf } from "@/atlante/notices";
import type { TNotice, TNoticeKind, TNoticeRow, TNoticeState, TNoticeTab } from "@/atlante/notices";
import { noticesCountKey } from "@/atlante/components/notifications/menu-count";
import { atlanteHomeService } from "@/atlante/services/home.service";
import { sheetFocus } from "@/atlante/sheet-focus";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";

/** The circle of the notices of Atlante: icon and colors of the type (design-system/sorgenti/gen20.py, TIPO). */
const CIRCLE: Record<TNoticeKind, { icon: ReactNode; className: string }> = {
  tocca_a_te: { icon: <UserOutline width={16} height={16} />, className: "bg-accent-subtle text-accent-primary" },
  da_guardare: { icon: <Eye size={16} />, className: "bg-info-subtle text-info-primary" },
  correzioni: { icon: <HistoryOutline width={16} height={16} />, className: "bg-warning-subtle text-warning-primary" },
  cliente: { icon: <AtlanteClientIcon className="size-4" />, className: "bg-warning-subtle text-warning-primary" },
  nessuna_correzione: {
    icon: <TickOutline width={16} height={16} />,
    className: "bg-success-subtle text-success-primary",
  },
  in_ritardo: { icon: <OverdueOutline width={16} height={16} />, className: "bg-danger-subtle text-danger-primary" },
  consegna_spostata: { icon: <DueDateOutline width={16} height={16} />, className: "bg-layer-1 text-secondary" },
  commento: { icon: <MessageSquare size={16} />, className: "bg-layer-1 text-secondary" },
  menzione: { icon: <MessageSquare size={16} />, className: "bg-layer-1 text-secondary" },
  da_assegnare: { icon: <MembersOutline width={16} height={16} />, className: "bg-layer-1 text-secondary" },
  promemoria: { icon: <ClockOutline width={16} height={16} />, className: "bg-layer-1 text-secondary" },
  chiusa: { icon: <TickCircleOutline width={16} height={16} />, className: "bg-success-subtle text-success-primary" },
};

function Face({ notice }: { notice: TNotice }) {
  if (notice.actor)
    return (
      <AtlantePersonAvatar
        id={notice.actor.id}
        name={notice.actor.name}
        avatarUrl={notice.actor.avatar_url}
        size="md"
      />
    );
  // The client's changes: the icon Clienti, as the client's notices.
  const circle = notice.field === "atlante_client_changes" ? CIRCLE.cliente : CIRCLE[notice.kind];
  return (
    <span className={cn("flex size-8 shrink-0 items-center justify-center rounded-full", circle.className)}>
      {circle.icon}
    </span>
  );
}

function Sentence({ notice, small = false }: { notice: TNotice; small?: boolean }) {
  return (
    <span className={cn("text-primary", small ? "text-caption-md-regular text-secondary" : "text-body-sm-regular")}>
      {notice.text.map(([part, style]) =>
        style === "b" ? (
          <strong key={`b:${part}`} className="font-semibold">
            {part}
          </strong>
        ) : (
          <span key={`t:${part}`}>{part}</span>
        )
      )}
    </span>
  );
}

const stop = (event: { stopPropagation: () => void }) => event.stopPropagation();

function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((item) => item !== value) : [...list, value];
}

/** A touch screen has no "passing over": there the actions of a row are under the three dots (Rick, 4 November). */
function useTouchScreen(): boolean {
  const [touch] = useState(() => typeof window !== "undefined" && window.matchMedia("(hover: none)").matches);
  return touch;
}

/** The day chosen in the calendar, at the hour of now: as 1 giorno, 3 giorni, lunedì. */
function atThisHour(day: Date): Date {
  const now = new Date();
  const when = new Date(day);
  when.setHours(now.getHours(), now.getMinutes(), 0, 0);
  return when;
}

/** The same job for every notice of a row (put off, archive), together. */
function eachOf(notices: TNotice[], job: (id: string) => Promise<unknown>) {
  return Promise.all(notices.map((one) => job(one.id)));
}

/** The actions of a row, for all its notices (Rick's test of the pezzo 5): Segna come letta, Rimanda (1 giorno,
 * 3 giorni, lunedì, scegli il giorno), Archivia. With the mouse they show passing over the row; on a touch screen
 * they are in the menu of the three dots, always there. */
function RowActions(props: { row: TNoticeRow; unread: boolean; onDone: () => void }) {
  const { row, unread, onDone } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { data: userProfile } = useUserProfile();
  const touch = useTouchScreen();
  const notice = row.latest;
  const notices = [row.latest, ...row.others];
  // The bar stays while a menu is open or the day is being chosen, also with the pointer out of the row.
  const [menuOpen, setMenuOpen] = useState(false);
  const [picking, setPicking] = useState(false);
  const keep = menuOpen || picking;
  const run = async (job: Promise<unknown>, message?: string) => {
    await job;
    if (message) setToast({ type: "success", title: message });
    onDone();
  };
  const read = () =>
    void run(
      unread
        ? atlanteHomeService.markNoticesRead(slug, unreadOf(row))
        : workspaceNotificationService.markNotificationAsUnread(slug, notice.id)
    );
  const snooze = (when: Date) =>
    void run(
      eachOf(notices, (id) =>
        workspaceNotificationService.updateNotificationById(slug, id, { snoozed_till: when.toISOString() })
      ),
      t("atlante.notices.snoozed")
    );
  const unsnooze = () =>
    void run(
      eachOf(
        notices.filter((one) => one.snoozed_till),
        // null takes the put off away (Plane's type has no null)
        (id) =>
          workspaceNotificationService.updateNotificationById(slug, id, { snoozed_till: null as unknown as undefined })
      ),
      t("atlante.notices.unsnoozed")
    );
  const archive = () =>
    void run(
      notice.archived
        ? eachOf(notices, (id) => workspaceNotificationService.markNotificationAsUnArchived(slug, id))
        : eachOf(notices, (id) => workspaceNotificationService.markNotificationAsArchived(slug, id)),
      notice.archived ? undefined : t("atlante.notices.archived")
    );
  // After the menu has closed: the calendar opens on the row, still on screen.
  const pick = () => setTimeout(() => setPicking(true), 0);
  const readLabel = unread ? t("atlante.notices.read") : t("atlante.notices.unread");
  const archiveLabel = notice.archived ? t("atlante.notices.unarchive") : t("atlante.notices.archive");
  const snoozeItems = (
    <>
      <MenuItem label={t("atlante.notices.snooze_1")} onClick={() => snooze(snoozeDate("1"))} />
      <MenuItem label={t("atlante.notices.snooze_3")} onClick={() => snooze(snoozeDate("3"))} />
      <MenuItem label={t("atlante.notices.snooze_monday")} onClick={() => snooze(snoozeDate("lunedi"))} />
      <MenuItem label={t("atlante.notices.snooze_pick")} onClick={pick} />
    </>
  );
  const tomorrow = new Date();
  tomorrow.setDate(tomorrow.getDate() + 1);
  tomorrow.setHours(0, 0, 0, 0);
  const button = "flex size-7 items-center justify-center rounded-md text-secondary hover:bg-layer-transparent-hover";
  return (
    <span
      className={cn(
        "absolute top-2 right-2 z-[2] items-center gap-0.5",
        touch
          ? "flex"
          : cn(
              "rounded-md border border-subtle bg-surface-1 p-0.5 shadow-raised-100",
              keep ? "flex" : "hidden group-hover:flex"
            )
      )}
      onClick={stop}
      onKeyDown={stop}
      role="toolbar"
      data-atlante="notice-actions"
    >
      {touch ? (
        <Menu onOpenChange={setMenuOpen}>
          <MenuTrigger
            render={
              <button
                type="button"
                className={cn(button, "size-8")}
                aria-label={t("atlante.notices.actions")}
                data-atlante="notice-actions-menu"
              />
            }
          >
            <MoreHorizontalOutline width={16} height={16} />
          </MenuTrigger>
          <MenuContent side="bottom" align="end">
            <MenuItem label={readLabel} onClick={read} />
            {notice.snoozed_till ? (
              <MenuItem label={t("atlante.notices.unsnooze")} onClick={unsnooze} />
            ) : (
              <MenuGroup>
                <MenuLabel>{t("atlante.notices.snooze")}</MenuLabel>
                {snoozeItems}
              </MenuGroup>
            )}
            <MenuItem label={archiveLabel} onClick={archive} />
          </MenuContent>
        </Menu>
      ) : (
        <>
          <button type="button" className={button} aria-label={readLabel} title={readLabel} onClick={read}>
            <TickOutline width={14} height={14} />
          </button>
          {notice.snoozed_till ? (
            <button
              type="button"
              className={button}
              aria-label={t("atlante.notices.unsnooze")}
              title={t("atlante.notices.unsnooze")}
              onClick={unsnooze}
            >
              <RestoreOutline width={14} height={14} />
            </button>
          ) : (
            <Menu onOpenChange={setMenuOpen}>
              <MenuTrigger
                render={
                  <button
                    type="button"
                    className={button}
                    aria-label={t("atlante.notices.snooze")}
                    title={t("atlante.notices.snooze")}
                  />
                }
              >
                <ClockOutline width={14} height={14} />
              </MenuTrigger>
              <MenuContent side="bottom" align="end">
                {snoozeItems}
              </MenuContent>
            </Menu>
          )}
          <button type="button" className={button} aria-label={archiveLabel} title={archiveLabel} onClick={archive}>
            <ArchiveOutline width={14} height={14} />
          </button>
        </>
      )}
      {/* "Scegli il giorno": the calendar of Atlante in Italian, as the one of the Consegna (not the browser's). */}
      <Popover open={picking} onOpenChange={setPicking}>
        <PopoverTrigger
          render={
            <button
              type="button"
              tabIndex={-1}
              aria-hidden
              className="pointer-events-none absolute right-0 bottom-0 size-px opacity-0"
            />
          }
        />
        <PopoverContent side="bottom" align="end">
          <PopoverBody>
            <div data-atlante="notice-snooze-calendar">
              <Calendar
                locale={italian}
                mode="single"
                defaultMonth={tomorrow}
                weekStartsOn={userProfile?.start_of_the_week}
                disabled={[{ before: tomorrow }]}
                onSelect={(day: Date | undefined) => {
                  if (!day) return;
                  setPicking(false);
                  snooze(atThisHour(day));
                }}
              />
            </div>
          </PopoverBody>
        </PopoverContent>
      </Popover>
    </span>
  );
}

const NoticeRow = observer(function NoticeRow(props: {
  row: TNoticeRow;
  selected: boolean;
  onOpen: (notice: TNotice, row?: TNoticeRow) => void;
  onDone: () => void;
}) {
  const { row, selected, onOpen, onDone } = props;
  const { t } = useTranslation();
  const { getClientById } = useAtlanteClient();
  const [all, setAll] = useState(false);
  const notice = row.latest;
  const client = notice.client_id ? getClientById(notice.client_id) : undefined;
  const unread = unreadOf(row).length > 0;
  // On a touch screen the three dots are always there: the sentence keeps clear of them.
  const touch = useTouchScreen();
  return (
    <div
      className={cn(
        "group relative flex gap-3 border-b border-subtle py-3 pr-4 pl-5 text-left hover:bg-layer-transparent-hover",
        { "bg-accent-subtle/40": unread, "border-l-2 border-l-accent-strong pl-[18px]": selected, "pr-11": touch }
      )}
      data-atlante="notice"
      data-kind={notice.kind}
      data-unread={unread}
    >
      {/* The whole row opens the task and reads all its notices; "e altri N" and the actions stay above it. */}
      <button
        type="button"
        className="absolute inset-0 cursor-pointer"
        onClick={() => onOpen(notice, row)}
        aria-label={notice.text.map(([part]) => part).join("")}
      />
      {unread && <span className="absolute top-1/2 left-2 size-1.5 -translate-y-1/2 rounded-full bg-accent-primary" />}
      <Face notice={notice} />
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <Sentence notice={notice} />
        {row.others.length > 0 && (
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation();
              setAll(!all);
            }}
            className="relative z-[1] w-fit text-caption-md-medium text-accent-primary hover:underline"
            data-atlante="notice-more"
          >
            {t("atlante.notices.more_with", {
              count: row.others.length,
              what: othersByKind(row.others)
                .map(({ kind, count }) => t(`atlante.notices.counted.${kind}`, { count }))
                .join(", "),
            })}
          </button>
        )}
        {all && (
          <span className="flex flex-col gap-1 border-l-2 border-subtle pl-2.5">
            {row.others.map((other) => (
              // Each one opens the task at its own place (the comment, the box of the delivery...).
              <button
                key={other.id}
                type="button"
                className="relative z-[1] text-left hover:underline"
                onClick={(event) => {
                  event.stopPropagation();
                  onOpen(other);
                }}
                data-atlante="notice-other"
                data-kind={other.kind}
              >
                <Sentence notice={other} small />
              </button>
            ))}
          </span>
        )}
        <span className="flex flex-wrap items-center gap-1.5 text-caption-md-regular text-tertiary">
          {client && <ClientCodeChip client={client} size="sm" />}
          {notice.project && <span className="truncate">{notice.project.name}</span>}
          <span>·</span>
          <span className="whitespace-nowrap">{notice.until ?? notice.when}</span>
        </span>
      </span>
      <RowActions row={row} unread={unread} onDone={onDone} />
    </div>
  );
});

const STATES: Exclude<TNoticeState, "">[] = ["non_lette", "rimandate", "archiviate"];

/** The filters: Non lette, Rimandate, Archiviate; Cliente, with the dot of its color; Tipo di avviso. */
const NoticeFilters = observer(function NoticeFilters(props: {
  state: TNoticeState;
  setState: (state: TNoticeState) => void;
  clients: string[];
  chosenClients: string[];
  setClients: (ids: string[]) => void;
  kinds: TNoticeKind[];
  chosenKinds: TNoticeKind[];
  setKinds: (kinds: TNoticeKind[]) => void;
}) {
  const { state, setState, clients, chosenClients, setClients, kinds, chosenKinds, setKinds } = props;
  const { t } = useTranslation();
  const { getClientById } = useAtlanteClient();
  const on = !!state || chosenClients.length > 0 || chosenKinds.length > 0;
  // A filter already chosen stays in the list, also when no notice of the view has it.
  const clientIds = [...clients, ...chosenClients.filter((id) => !clients.includes(id))];
  const kindKeys = [...kinds, ...chosenKinds.filter((kind) => !kinds.includes(kind))];
  return (
    <Popover>
      <PopoverTrigger
        render={
          <button
            type="button"
            className={cn(
              "flex size-8 items-center justify-center rounded-md border border-subtle-1 text-secondary hover:bg-layer-transparent-hover",
              { "border-accent-strong text-accent-primary": on }
            )}
            aria-label={t("atlante.notices.filters")}
            data-atlante="notice-filters"
          />
        }
      >
        <FilterOutline width={14} height={14} />
      </PopoverTrigger>
      <PopoverContent variant="rich" side="bottom" align="end">
        <PopoverBody>
          <div
            // as wide as the panel: the lines between the groups reach its edge (Rick's test of the pezzo 5)
            className="flex max-h-[min(640px,80vh)] w-full min-w-64 flex-col gap-1 overflow-y-auto p-1"
            data-atlante="notice-filters-menu"
          >
            {STATES.map((value) => (
              <Checkbox
                key={value}
                label={t(`atlante.notices.states.${value}`)}
                checked={state === value}
                onCheckedChange={() => setState(state === value ? "" : value)}
              />
            ))}
            {clientIds.length > 0 && (
              <>
                <span className="mt-1.5 border-t border-subtle pt-1.5 text-caption-md-medium text-tertiary">
                  {t("atlante.notices.client")}
                </span>
                {clientIds.map((id) => {
                  const client = getClientById(id);
                  if (!client) return null;
                  return (
                    <span key={id} className="flex items-center gap-2">
                      <Checkbox
                        label=""
                        checked={chosenClients.includes(id)}
                        onCheckedChange={() => setClients(toggle(chosenClients, id))}
                      />
                      <span className="size-2 shrink-0 rounded-full" style={{ backgroundColor: client.color }} />
                      <span className="truncate text-body-sm-regular">{client.name}</span>
                    </span>
                  );
                })}
              </>
            )}
            {kindKeys.length > 0 && (
              <>
                <span className="mt-1.5 border-t border-subtle pt-1.5 text-caption-md-medium text-tertiary">
                  {t("atlante.notices.kind")}
                </span>
                {kindKeys.map((kind) => (
                  <Checkbox
                    key={kind}
                    label={t(`atlante.notices.kinds.${kind}`)}
                    checked={chosenKinds.includes(kind)}
                    onCheckedChange={() => setKinds(toggle(chosenKinds, kind))}
                  />
                ))}
              </>
            )}
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
});

/** The list of the page Notifiche (screen 13, pezzo 5): 440 px on the left, the whole width on the phone; the task
 * opens on the right, at the right place. */
export const AtlanteNotificationsList = observer(function AtlanteNotificationsList() {
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { t } = useTranslation();
  useAtlanteClientsLoader();
  const { setPeekIssue } = useIssueDetail();
  const { currentSelectedNotificationId, setCurrentSelectedNotificationId, getUnreadNotificationsCount } =
    useWorkspaceNotifications();
  const [width] = useSize();
  // Leaving the page, the sheet opens as usual again.
  useEffect(() => () => sheetFocus.clear(), []);
  const [tab, setTab] = useState<TNoticeTab>("tutte");
  const [state, setState] = useState<TNoticeState>("");
  const [clients, setClients] = useState<string[]>([]);
  const [kinds, setKinds] = useState<TNoticeKind[]>([]);
  const { data, mutate } = useSWR(
    slug ? ["ATLANTE_NOTICES", slug, tab, state, clients.join(","), kinds.join(",")] : null,
    () =>
      atlanteHomeService.getNotices(slug, {
        scheda: tab,
        stato: state,
        clienti: clients.join(","),
        tipi: kinds.join(","),
      }),
    { keepPreviousData: true }
  );
  const refresh = () => {
    void mutate();
    void getUnreadNotificationsCount(slug);
    void mutateGlobal(noticesCountKey(slug));
  };
  const phone = !!width && width < 768;
  /** Opening a row reads all its notices (Rick's test of the pezzo 5); one of "e altri N", only that one. */
  const open = async (notice: TNotice, row?: TNoticeRow) => {
    if (!notice.issue.id || !notice.project) return;
    sheetFocus.set(notice.issue.id, notice.open.section, notice.open.comment_id);
    setCurrentSelectedNotificationId(notice.id);
    setPeekIssue({ workspaceSlug: slug, projectId: notice.project.id, issueId: notice.issue.id });
    const unread = row ? unreadOf(row) : notice.read ? [] : [notice.id];
    if (unread.length > 0) {
      await atlanteHomeService.markNoticesRead(slug, unread);
      refresh();
    }
  };
  const markAll = async () => {
    await atlanteHomeService.markAllNoticesRead(slug, tab);
    refresh();
  };
  const groups = data ? noticeGroups(data.rows, data.today) : [];
  const hidden = phone && !!currentSelectedNotificationId;

  return (
    <div
      className={cn(
        "flex h-full shrink-0 flex-col overflow-hidden border-r border-subtle bg-surface-1",
        hidden ? "w-0 border-r-0" : "w-full md:w-[440px]"
      )}
      data-atlante="notices"
    >
      <div className="flex h-[52px] shrink-0 items-center gap-2 border-b border-subtle px-5">
        <InboxOutline width={16} height={16} className="text-tertiary" />
        <span className="flex-1 text-body-md-medium text-primary">{t("atlante.notices.title")}</span>
        <button
          type="button"
          onClick={() => void markAll()}
          className="flex h-8 items-center gap-1.5 rounded-md border border-subtle-1 px-2.5 text-body-sm-regular text-primary hover:bg-layer-transparent-hover"
          aria-label={t("atlante.notices.mark_all")}
          data-atlante="notices-mark-all"
        >
          <TickOutline width={14} height={14} />
          <span className="hidden sm:inline">{t("atlante.notices.mark_all")}</span>
        </button>
        <NoticeFilters
          state={state}
          setState={setState}
          clients={data?.clients ?? []}
          chosenClients={clients}
          setClients={setClients}
          kinds={data?.kinds ?? []}
          chosenKinds={kinds}
          setKinds={setKinds}
        />
      </div>
      <div className="flex shrink-0 gap-5 border-b border-subtle px-5" role="tablist">
        {(["tutte", "menzioni"] as TNoticeTab[]).map((key) => {
          const count = data?.counts[key] ?? 0;
          return (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              onClick={() => setTab(key)}
              className={cn(
                "flex h-10 items-center gap-1.5 border-b-2 text-body-sm-medium",
                tab === key ? "border-accent-strong text-accent-primary" : "border-transparent text-secondary"
              )}
              data-atlante={`notices-tab-${key}`}
            >
              {t(`atlante.notices.tabs.${key}`)}
              {count > 0 && (
                <span
                  className={cn(
                    "flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[10px] font-semibold",
                    // the number of the tab chosen in the main color, the other in grey (Rick's test of the pezzo 5)
                    tab === key ? "bg-accent-primary text-on-color" : "bg-layer-1 text-secondary"
                  )}
                >
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>
      <div className="flex-1 overflow-y-auto" data-atlante="notices-list">
        {data && groups.length === 0 && (
          <p className="px-6 py-10 text-center text-body-sm-regular text-tertiary" data-atlante="notices-empty">
            {t(
              state
                ? `atlante.notices.empty_${state}`
                : clients.length || kinds.length
                  ? "atlante.notices.empty_filters"
                  : tab === "menzioni"
                    ? "atlante.notices.empty_mentions"
                    : "atlante.notices.empty"
            )}
          </p>
        )}
        {groups.map((block) => (
          <section key={block.group}>
            <h3 className="px-5 pt-3 pb-1.5 text-caption-md-medium text-tertiary">
              {t(`atlante.notices.groups.${block.group}`)}
            </h3>
            {block.rows.map((row) => (
              <NoticeRow
                key={row.key}
                row={row}
                selected={currentSelectedNotificationId === row.latest.id}
                onOpen={(notice, opened) => void open(notice, opened)}
                onDone={refresh}
              />
            ))}
          </section>
        ))}
      </div>
    </div>
  );
});
