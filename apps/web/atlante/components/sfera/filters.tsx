/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { ReactNode } from "react";
import { sortBy } from "lodash-es";
import { observer } from "mobx-react";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { ChevronDownOutline, DueDateOutline, FilterOutline, MembersOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { ClientCodeChip } from "@/atlante/components/client-badge";
import { AtlanteClientIcon } from "@/atlante/components/client-icon";
import { useAtlanteClient, useAtlanteClientsLoader } from "@/atlante/hooks/use-atlante-client";
import type { TFilterIssue } from "@/atlante/sfera";
import type { TSferaDelivery, TSferaOptions } from "@/atlante/sfera-options";

/** A quick filter: Plane's button, with the border of the main color when it is on. */
function FilterButton(props: { icon: ReactNode; label: string; on: boolean; name: string }) {
  const { icon, label, on, name } = props;
  return (
    <span
      className={cn(
        "flex h-8 items-center gap-1.5 rounded-md border bg-surface-1 px-2.5 text-body-sm-regular whitespace-nowrap text-primary",
        on ? "border-accent-strong" : "border-subtle-1 hover:bg-layer-transparent-hover"
      )}
      data-atlante={name}
      data-on={on}
    >
      {icon}
      {label}
      <ChevronDownOutline width={14} height={14} className="text-tertiary" />
    </span>
  );
}

function Choice<T extends string>(props: {
  icon: ReactNode;
  label: string;
  on: boolean;
  name: string;
  value: T;
  items: { value: T; label: string }[];
  onChange: (value: T) => void;
}) {
  const { icon, label, on, name, value, items, onChange } = props;
  return (
    <Menu>
      <MenuTrigger render={<button type="button" />}>
        <FilterButton icon={icon} label={label} on={on} name={name} />
      </MenuTrigger>
      <MenuContent side="bottom" align="end">
        {items.map((item) => (
          <MenuItem
            key={item.value}
            label={item.label}
            selected={item.value === value}
            onClick={() => onChange(item.value)}
          />
        ))}
      </MenuContent>
    </Menu>
  );
}

/** The tasks counted next to the clients: the open ones (the done ones only in Fatto). */
const open = (issue: TFilterIssue) => issue.atlante_moment !== "fatto";

/** Clienti: with search, every client with its code and how many tasks (or releases) it has, and "Solo i clienti
 * che segui" at the bottom. */
const ClientsFilter = observer(function ClientsFilter(props: {
  options: TSferaOptions;
  issues: TFilterIssue[];
  counting: TFilterIssue[];
  onlyFollowed?: boolean;
  noneFollowed?: boolean;
  counted: (issue: TFilterIssue) => boolean;
  countLabel: (count: number) => string;
}) {
  const { options, issues, counting, onlyFollowed, noneFollowed, counted, countLabel } = props;
  const { t } = useTranslation();
  useAtlanteClientsLoader();
  const { getClientById } = useAtlanteClient();
  const [search, setSearch] = useState("");
  const counts = new Map<string, number>();
  for (const issue of issues) if (issue.atlante_client_id) counts.set(issue.atlante_client_id, 0);
  for (const issue of counting)
    if (issue.atlante_client_id && counted(issue))
      counts.set(issue.atlante_client_id, (counts.get(issue.atlante_client_id) ?? 0) + 1);
  const clients = sortBy(
    Array.from(counts.keys())
      .map((id) => getClientById(id))
      .filter((client) => !!client),
    (client) => client.name.toLowerCase()
  ).filter((client) => client.name.toLowerCase().includes(search.toLowerCase()));
  const chosen = options.clients;
  const label =
    chosen.length === 1
      ? (getClientById(chosen[0])?.name ?? "")
      : chosen.length
        ? t("atlante.sfera.filters.n_clients", { count: chosen.length })
        : onlyFollowed
          ? t("atlante.sfera.filters.followed")
          : t("atlante.sfera.filters.all_m");
  return (
    <Popover>
      <PopoverTrigger render={<button type="button" />}>
        <FilterButton
          icon={<AtlanteClientIcon className="size-3.5 text-tertiary" />}
          label={`${t("atlante.sfera.filters.clients")}: ${chosen.length || onlyFollowed ? label : t("atlante.sfera.filters.all_m")}`}
          on={!!chosen.length || !!onlyFollowed}
          name="sfera-filter-clients"
        />
      </PopoverTrigger>
      <PopoverContent variant="rich" side="bottom" align="end">
        <PopoverBody>
          <div className="flex w-[320px] max-w-[calc(100vw-32px)] flex-col gap-1" data-atlante="sfera-clients-menu">
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder={t("atlante.sfera.filters.search")}
              className="mb-1 h-8 rounded-md border border-subtle px-2 text-body-sm-regular outline-none"
            />
            <Checkbox
              label={t("atlante.sfera.filters.all_clients")}
              checked={!chosen.length && !onlyFollowed}
              onCheckedChange={() => {
                options.set("clients", []);
                if (onlyFollowed) options.set("onlyFollowed", false);
              }}
            />
            <span className="my-1 border-t border-subtle" />
            {clients.map((client) => (
              <span key={client.id} className="flex items-center gap-2">
                <Checkbox
                  label=""
                  checked={chosen.includes(client.id)}
                  onCheckedChange={() => options.toggleClient(client.id)}
                />
                <ClientCodeChip client={client} />
                <span className="flex-1 truncate text-body-sm-regular">{client.name}</span>
                <span className="shrink-0 text-caption-md-regular whitespace-nowrap text-tertiary">
                  {countLabel(counts.get(client.id) ?? 0)}
                </span>
              </span>
            ))}
            {onlyFollowed !== undefined && (
              <>
                <span className="my-1 border-t border-subtle" />
                <Checkbox
                  label={t("atlante.sfera.filters.followed")}
                  checked={onlyFollowed}
                  onCheckedChange={(value) => options.set("onlyFollowed", value === true)}
                />
                {noneFollowed && (
                  <span className="pl-6 text-caption-sm-regular text-tertiary" data-atlante="sfera-none-followed">
                    {t("atlante.sfera.filters.none_followed")}
                  </span>
                )}
              </>
            )}
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
});

type Props = {
  options: TSferaOptions;
  issues: TFilterIssue[];
  /** Which filters: the Sfera has all four (without Consegna in the Calendar), Il tuo lavoro Clienti and Tipo. */
  person?: boolean;
  delivery?: boolean;
  onlyFollowed?: boolean;
  /** "Solo i clienti che segui" is there, but the person follows no project. */
  noneFollowed?: boolean;
  /** Which tasks count next to the clients: the open ones, unless said otherwise (the Calendar: its month). */
  counted?: (issue: TFilterIssue) => boolean;
  /** The tasks left by the other quick filters (Persona, Tipo, Consegna): the numbers next to the clients are the
   * ones the rows show. All the tasks, if not given. */
  counting?: TFilterIssue[];
  countLabel?: (count: number) => string;
  /** Where the filters stand: on the right under the bar, or from the left in the window of a view. */
  align?: "start" | "end";
};

/** The quick filters, under the bar on the right (regole_sfera.py). */
export const AtlanteQuickFilters = observer(function AtlanteQuickFilters(props: Props) {
  const {
    options,
    issues,
    person = true,
    delivery = true,
    onlyFollowed,
    noneFollowed,
    counted,
    counting,
    countLabel,
    align = "end",
  } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const people = sortBy(
    Array.from(new Set(issues.flatMap((issue) => issue.assignee_ids ?? []))).map((id) => ({
      value: id,
      label: getUserDetails(id)?.first_name || getUserDetails(id)?.display_name || "",
    })),
    (item) => item.label.toLowerCase()
  );
  const kinds = sortBy(
    Array.from(new Set(issues.map((issue) => issue.atlante_work_type).filter((kind) => !!kind))).map((kind) => ({
      value: kind as string,
      label: t(`atlante.work_types.${kind}`),
    })),
    (item) => item.label
  );
  const deliveries: TSferaDelivery[] = ["tutte", "ritardo", "oggi", "settimana", "prossima"];
  return (
    <span
      // On the phone the filters are rows from the left, the whole width (Rick, 17 November); on the computer as before.
      className={cn(
        "flex flex-wrap items-center gap-2 max-md:w-full max-md:justify-start",
        align === "end" ? "md:justify-end" : "justify-start"
      )}
      data-atlante="sfera-filters"
    >
      {person && (
        <Choice
          name="sfera-filter-person"
          icon={<MembersOutline width={14} height={14} className="text-tertiary" />}
          label={`${t("atlante.sfera.filters.person")}: ${
            options.executor
              ? getUserDetails(options.executor)?.first_name || getUserDetails(options.executor)?.display_name || ""
              : t("atlante.sfera.filters.all_f")
          }`}
          on={!!options.executor}
          value={options.executor ?? ""}
          items={[{ value: "", label: t("atlante.sfera.filters.everybody") }, ...people]}
          onChange={(value) => options.set("executor", value || null)}
        />
      )}
      <ClientsFilter
        options={options}
        issues={issues}
        counting={counting ?? issues}
        onlyFollowed={onlyFollowed}
        noneFollowed={noneFollowed}
        counted={counted ?? open}
        countLabel={countLabel ?? ((count) => t("atlante.sfera.tasks", { count }))}
      />
      <Choice
        name="sfera-filter-type"
        icon={<FilterOutline width={14} height={14} className="text-tertiary" />}
        label={`${t("atlante.sfera.filters.work_type")}: ${
          options.workType ? t(`atlante.work_types.${options.workType}`) : t("atlante.sfera.filters.all_m")
        }`}
        on={!!options.workType}
        value={options.workType ?? ""}
        items={[{ value: "", label: t("atlante.sfera.filters.all_types") }, ...kinds]}
        onChange={(value) => options.set("workType", value || null)}
      />
      {delivery && (
        <Choice<TSferaDelivery>
          name="sfera-filter-delivery"
          icon={<DueDateOutline width={14} height={14} className="text-tertiary" />}
          label={`${t("atlante.sfera.filters.delivery")}: ${t(
            `atlante.sfera.filters.delivery_items.${options.delivery}`
          ).toLowerCase()}`}
          on={options.delivery !== "tutte"}
          value={options.delivery}
          items={deliveries.map((value) => ({ value, label: t(`atlante.sfera.filters.delivery_items.${value}`) }))}
          onChange={(value) => options.set("delivery", value)}
        />
      )}
    </span>
  );
});
