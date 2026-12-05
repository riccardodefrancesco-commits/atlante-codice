/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Dialog, DialogContent } from "@makeplane/propel/components/dialog";
import { Field } from "@makeplane/propel/components/field";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { InfoOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { CalendarChoice } from "@/atlante/components/calendar/toolbar";
import { useAtlanteClient } from "@/atlante/hooks/use-atlante-client";
import { atlanteHomeService } from "@/atlante/services/home.service";
import type { TFilterIssue } from "@/atlante/sfera";
import { draftSferaOptions } from "@/atlante/sfera-options";
import type { TSferaGroups, TSferaRows, TSferaView } from "@/atlante/sfera-options";
import { canShowPhases, filterCount, nameProblem, newTaskFacts, settingsOf } from "@/atlante/sfera-views";
import type { TAtlanteSferaView, TAtlanteSferaViewAccess, TAtlanteSferaViewSettings } from "@/atlante/types";
import { AtlanteQuickFilters } from "./filters";

const LAYOUTS: TSferaView[] = ["bacheca", "elenco", "calendario", "tabella"];
const ROWS: TSferaRows[] = ["cliente", "persona", "tipo", "progetto", "nessuna"];
const GROUPS: TSferaGroups[] = ["cliente", "persona", "tipo", "progetto", "momento"];
const LABEL = "text-body-xs-medium text-secondary";

export type TViewDialog = {
  /** "screen": "Salva come nuova vista", with what is on the screen; "new": "Nuova vista", from zero; "edit":
   * "Modifica" of a saved view. */
  mode: "screen" | "new" | "edit";
  name: string;
  access: TAtlanteSferaViewAccess;
  settings: TAtlanteSferaViewSettings;
  filters: Record<string, unknown>;
  view?: TAtlanteSferaView;
};

type Props = TViewDialog & {
  workspaceSlug: string;
  views: TAtlanteSferaView[];
  /** The tasks of the Sfera: the people, the clients and the kinds of work the filters can choose. */
  issues: TFilterIssue[];
  onSaved: (view: TAtlanteSferaView, how: "created" | "saved") => void;
  onClose: () => void;
};

/** "Colonne: Momenti | Fasi", as in the bar of the Board. */
export function ColumnsChoice(props: {
  value: TAtlanteSferaViewSettings["columns"];
  onChange: (value: TAtlanteSferaViewSettings["columns"]) => void;
}) {
  const { value, onChange } = props;
  const { t } = useTranslation();
  const items: TAtlanteSferaViewSettings["columns"][] = ["momenti", "fasi"];
  return (
    <span className="flex items-center gap-2 text-caption-md-regular text-tertiary" data-atlante="sfera-columns">
      {t("atlante.sfera.views.columns")}
      <span className="flex items-center rounded-md border border-subtle-1 bg-layer-1 p-0.5" role="radiogroup">
        {items.map((item) => (
          <button
            key={item}
            type="button"
            role="radio"
            aria-checked={value === item}
            onClick={() => onChange(item)}
            className={cn(
              "h-6 rounded-sm px-2.5 text-caption-md-medium",
              value === item ? "bg-surface-1 text-primary shadow-raised-100" : "text-tertiary hover:text-secondary"
            )}
            data-atlante={`sfera-columns-${item}`}
          >
            {t(item === "fasi" ? "atlante.sfera.views.columns_phases" : "atlante.sfera.views.columns_moments")}
          </button>
        ))}
      </span>
    </span>
  );
}

/** One of the choices of "Chi la vede". */
function Who(props: {
  on: boolean;
  disabled: boolean;
  label: string;
  hint?: string;
  onClick: () => void;
  name: string;
}) {
  const { on, disabled, label, hint, onClick, name } = props;
  return (
    <button
      type="button"
      role="radio"
      aria-checked={on}
      disabled={disabled}
      onClick={onClick}
      className={cn("flex items-start gap-3 rounded-md px-2.5 py-2 text-left", {
        "bg-layer-1": on,
        "hover:bg-layer-transparent-hover": !on && !disabled,
        "cursor-not-allowed opacity-60": disabled,
      })}
      data-atlante={name}
    >
      <span
        className={cn(
          "mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-full border",
          on ? "border-accent-strong" : "border-strong"
        )}
      >
        {on && <span className="size-2 rounded-full bg-accent-primary" />}
      </span>
      <span className="flex flex-col">
        <span className="text-body-sm-medium text-primary">{label}</span>
        {hint && <span className="text-caption-md-regular text-tertiary">{hint}</span>}
      </span>
    </button>
  );
}

/** The window "Nuova vista" (docs/proposta-bacheca-di-reparto.md, "Come si crea una vista"): the name; what it shows
 * (the quick filters); how it shows it (the view it opens with, the columns by moment or by phase when the kind of
 * work is one, the rows); who sees it; and the row that says what the tasks made from it take. Release 0.5: "Solo
 * io" or "Chi vede la Sfera"; the choice by name comes with the permissions of the 0.6. */
export const AtlanteSferaViewDialog = observer(function AtlanteSferaViewDialog(props: Props) {
  const { workspaceSlug, mode, view, views, issues, filters, onSaved, onClose } = props;
  const { t } = useTranslation();
  const { getClientById } = useAtlanteClient();
  const [draft] = useState(() => draftSferaOptions(props.settings));
  const [name, setName] = useState(props.name);
  const [access, setAccess] = useState<TAtlanteSferaViewAccess>(props.access);
  const [sending, setSending] = useState(false);
  const [touched, setTouched] = useState(false);
  const [refused, setRefused] = useState<string | null>(null);
  const editing = mode === "edit";
  // Who sees the view is the choice of who made it: an admin changes the rest.
  const ownAccess = !editing || !!view?.mine;
  const problem = nameProblem(name, views, t("atlante.sfera.views.all_work"), view?.id);
  const settings = settingsOf(draft);
  const facts = newTaskFacts(settings);
  const board = draft.view === "bacheca";
  const kind = facts.workType ? t(`atlante.work_types.${facts.workType}`) : "";
  const client = facts.clientId ? (getClientById(facts.clientId)?.name ?? "") : "";
  const plane = filterCount(filters);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setTouched(true);
    if (problem || sending) return;
    setSending(true);
    setRefused(null);
    try {
      const body = { name: name.trim(), settings, ...(ownAccess ? { access } : {}) };
      const saved =
        editing && view
          ? await atlanteHomeService.updateSferaView(workspaceSlug, view.id, body)
          : await atlanteHomeService.createSferaView(workspaceSlug, { ...body, access, filters });
      onSaved(saved, editing ? "saved" : "created");
    } catch (error) {
      const message = (error as { error?: string } | undefined)?.error;
      if (message) setRefused(message);
      else setToast({ type: "error", title: t("atlante.sfera.views.error"), message: t("atlante.sfera.views.retry") });
    } finally {
      setSending(false);
    }
  };

  const section = (label: string, children: ReactNode) => (
    <div className="flex flex-col gap-2">
      <span className={LABEL}>{label}</span>
      {children}
    </div>
  );

  return (
    <Dialog
      open
      disablePointerDismissal
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent size="md">
        <form onSubmit={(event) => void submit(event)} data-atlante="sfera-view-dialog">
          <div className="flex flex-col gap-5 p-5">
            <div className="flex flex-col gap-1">
              <h3 className="text-18 font-medium text-secondary">
                {t(editing ? "atlante.sfera.views.dialog.title_edit" : "atlante.sfera.views.dialog.title_new")}
              </h3>
              <p className="text-body-xs-regular text-tertiary">
                {t(
                  editing
                    ? "atlante.sfera.views.dialog.hint_edit"
                    : mode === "screen"
                      ? "atlante.sfera.views.dialog.hint_screen"
                      : "atlante.sfera.views.dialog.hint_new"
                )}
              </p>
            </div>
            <div className="flex flex-col gap-1">
              <label className={LABEL} htmlFor="atlante-sfera-view-name">
                {t("atlante.sfera.views.dialog.name")}
              </label>
              <Field name="nome" invalid={touched && !!problem}>
                <InputGroup size="lg">
                  <Input
                    id="atlante-sfera-view-name"
                    size="lg"
                    name="nome"
                    value={name}
                    maxLength={80}
                    placeholder={t("atlante.sfera.views.dialog.name_placeholder")}
                    onChange={(event) => {
                      setName(event.target.value);
                      setRefused(null);
                    }}
                  />
                </InputGroup>
              </Field>
              {((touched && problem) || refused) && (
                <span
                  className="text-caption-md-regular text-danger-primary"
                  role="alert"
                  data-atlante="sfera-view-error"
                >
                  {touched && problem
                    ? t(
                        problem === "empty"
                          ? "atlante.sfera.views.dialog.name_empty"
                          : problem === "long"
                            ? "atlante.sfera.views.dialog.name_long"
                            : "atlante.sfera.views.dialog.name_taken"
                      )
                    : refused}
                </span>
              )}
            </div>
            {section(
              t("atlante.sfera.views.dialog.what"),
              <>
                <span className="flex" data-atlante="sfera-view-what">
                  <AtlanteQuickFilters
                    options={draft}
                    issues={issues}
                    delivery={draft.view !== "calendario"}
                    onlyFollowed={draft.onlyFollowed ?? false}
                    align="start"
                  />
                </span>
                {plane > 0 && (
                  <span className="text-caption-md-regular text-tertiary">
                    {t("atlante.sfera.views.dialog.plane_filters", { count: plane })}
                  </span>
                )}
              </>
            )}
            {section(
              t("atlante.sfera.views.dialog.how"),
              <span className="flex flex-wrap items-center gap-3" data-atlante="sfera-view-how">
                <CalendarChoice
                  name="sfera-view-layout"
                  label={t(`atlante.sfera.views.layout.${draft.view}`)}
                  value={draft.view}
                  items={LAYOUTS.map((layout) => ({ value: layout, label: t(`atlante.sfera.views.layout.${layout}`) }))}
                  onChange={(layout) => draft.set("view", layout)}
                />
                {board && canShowPhases(draft.workType) && (
                  <ColumnsChoice value={settings.columns} onChange={(columns) => draft.set("columns", columns)} />
                )}
                {board && (
                  <span className="flex items-center gap-2 text-caption-md-regular text-tertiary">
                    {t("atlante.sfera.rows_by")}
                    <CalendarChoice
                      name="sfera-view-rows"
                      label={t(`atlante.sfera.rows.${draft.rows}`)}
                      value={draft.rows}
                      items={ROWS.map((row) => ({ value: row, label: t(`atlante.sfera.rows.${row}`) }))}
                      onChange={(row) => draft.set("rows", row)}
                    />
                  </span>
                )}
                {draft.view === "elenco" && (
                  <span className="flex items-center gap-2 text-caption-md-regular text-tertiary">
                    {t("atlante.sfera.group_by")}
                    <CalendarChoice
                      name="sfera-view-groups"
                      label={t(`atlante.sfera.rows.${draft.groups}`)}
                      value={draft.groups}
                      items={GROUPS.map((group) => ({ value: group, label: t(`atlante.sfera.rows.${group}`) }))}
                      onChange={(group) => draft.set("groups", group)}
                    />
                  </span>
                )}
              </span>
            )}
            {section(
              t("atlante.sfera.views.dialog.who"),
              <>
                <div className="flex flex-col gap-1" role="radiogroup" data-atlante="sfera-view-who">
                  <Who
                    name="sfera-view-who-io"
                    on={access === "io"}
                    disabled={!ownAccess}
                    label={t("atlante.sfera.views.only_me")}
                    onClick={() => setAccess("io")}
                  />
                  <Who
                    name="sfera-view-who-sfera"
                    on={access === "sfera"}
                    disabled={!ownAccess}
                    label={t("atlante.sfera.views.who_sees_sfera")}
                    hint={t("atlante.sfera.views.who_sees_sfera_hint")}
                    onClick={() => setAccess("sfera")}
                  />
                </div>
                {!ownAccess && (
                  <span className="text-caption-md-regular text-tertiary">
                    {t("atlante.sfera.views.dialog.who_owner")}
                  </span>
                )}
              </>
            )}
            <p
              className="flex items-start gap-2 rounded-md bg-accent-subtle px-3 py-2.5 text-body-xs-regular text-secondary"
              data-atlante="sfera-view-tasks"
            >
              <InfoOutline width={14} height={14} className="mt-0.5 shrink-0 text-accent-primary" />
              <span>
                {facts.workType
                  ? t("atlante.sfera.views.dialog.new_tasks_type", { type: kind })
                  : t("atlante.sfera.views.dialog.new_tasks_any")}
                {client ? ` ${t("atlante.sfera.views.dialog.new_tasks_client", { client })}` : ""}
              </span>
            </p>
          </div>
          <div className="flex items-center justify-end gap-2 border-t-[0.5px] border-subtle px-5 py-4">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              onClick={onClose}
              label={t("atlante.sfera.views.dialog.cancel")}
            />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              type="submit"
              loading={sending}
              label={t(
                editing
                  ? sending
                    ? "atlante.sfera.views.dialog.saving"
                    : "atlante.sfera.views.dialog.save"
                  : sending
                    ? "atlante.sfera.views.dialog.creating"
                    : "atlante.sfera.views.dialog.create"
              )}
              data-atlante="sfera-view-submit"
            />
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
});
