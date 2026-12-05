/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Popover, PopoverBody, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  AddOutline,
  BoardLayoutOutline,
  CalendarLayoutOutline,
  ChevronDownOutline,
  CopyOutline,
  DeleteOutline,
  EditOutline,
  ListLayoutOutline,
  LockOutline,
  MembersOutline,
  MoreHorizontalOutline,
  TableLayoutOutline,
  TickOutline,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { AtlanteSferaIcon } from "@/atlante/components/sfera-icon";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";
import { sferaViewWindows } from "@/atlante/sfera-view-windows";
import type { TAtlanteSferaView, TAtlanteSferaViewSettings } from "@/atlante/types";

const ROW = "flex h-8 w-full items-center gap-2 rounded-md px-2 text-left text-body-sm-regular";

/** The icon of the view a saved view opens with. */
function LayoutIcon({ layout }: { layout: TAtlanteSferaViewSettings["layout"] }) {
  const size = { width: 14, height: 14, className: "shrink-0 text-tertiary" };
  if (layout === "elenco") return <ListLayoutOutline {...size} />;
  if (layout === "calendario") return <CalendarLayoutOutline {...size} />;
  if (layout === "tabella") return <TableLayoutOutline {...size} />;
  return <BoardLayoutOutline {...size} />;
}

/** Who sees a view: only who made it (their photo and a lock), or who sees the Sfera. */
const WhoSees = observer(function WhoSees({ view }: { view: TAtlanteSferaView }) {
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const owner = getUserDetails(view.owner_id);
  const name = owner ? owner.first_name || owner.display_name : "";
  const made = name ? ` · ${t("atlante.sfera.views.made_by", { name })}` : "";
  return view.access === "io" ? (
    <Tooltip label={`${t("atlante.sfera.views.only_me")}${made}`}>
      <span className="flex shrink-0 items-center gap-1" data-atlante="sfera-view-who-icon">
        <AtlantePersonAvatar id={view.owner_id} />
        <LockOutline width={12} height={12} className="text-tertiary" />
      </span>
    </Tooltip>
  ) : (
    <Tooltip label={`${t("atlante.sfera.views.who_sees_sfera")}${made}`}>
      <span className="flex shrink-0 items-center" data-atlante="sfera-view-who-icon">
        <MembersOutline width={14} height={14} className="text-tertiary" />
      </span>
    </Tooltip>
  );
});

type Props = {
  views: TAtlanteSferaView[];
  /** The view on the screen; null for "Tutto il lavoro". */
  current: TAtlanteSferaView | null;
  onChoose: (view: TAtlanteSferaView | null) => void;
  /** On the phone the views are chosen; they are made and changed from the computer. */
  onlyChoose?: boolean;
};

/** The menu of the views, next to the title of the Sfera (docs/proposta-bacheca-di-reparto.md, "Il menu delle
 * viste"): the name of the view on the screen with an arrow; inside, "Tutto il lavoro" (always there, nobody takes
 * it away), the saved views with who sees them and their three dots (Modifica, Duplica, Elimina), and at the bottom
 * "Nuova vista" and "Salva come nuova vista". */
export const AtlanteSferaViewMenu = observer(function AtlanteSferaViewMenu(props: Props) {
  const { views, current, onChoose, onlyChoose = false } = props;
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);
  const choose = (view: TAtlanteSferaView | null) => {
    close();
    onChoose(view);
  };
  const action = (icon: ReactNode, label: string, name: string, run: () => void) => (
    <button
      type="button"
      onClick={() => {
        close();
        run();
      }}
      className={cn(ROW, "text-accent-primary hover:bg-layer-transparent-hover")}
      data-atlante={name}
    >
      {icon}
      {label}
    </button>
  );

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <Button
            variant="ghost"
            size="md"
            stretch="auto"
            label={current?.name ?? t("atlante.sfera.views.all_work")}
            icon={<ChevronDownOutline width={14} height={14} />}
            iconPosition="end"
            aria-label={t("atlante.sfera.views.menu_open")}
            data-atlante="sfera-view-menu"
          />
        }
      />
      <PopoverContent variant="rich" side="bottom" align="start">
        <PopoverBody>
          <div className="flex w-[300px] max-w-[calc(100vw-32px)] flex-col gap-0.5" data-atlante="sfera-views">
            <span className="px-2 pb-1 text-caption-md-medium text-tertiary">
              {t("atlante.sfera.views.menu_title")}
            </span>
            <button
              type="button"
              onClick={() => choose(null)}
              className={cn(ROW, "hover:bg-layer-transparent-hover", { "bg-layer-1": !current })}
              data-atlante="sfera-view-all"
              aria-current={!current}
            >
              <AtlanteSferaIcon className="size-3.5 shrink-0 text-tertiary" />
              <span className="truncate text-primary">{t("atlante.sfera.views.all_work")}</span>
              <span className="text-caption-md-regular text-tertiary">· {t("atlante.sfera.views.default")}</span>
              {!current && <TickOutline width={14} height={14} className="ml-auto shrink-0 text-secondary" />}
            </button>
            {views.map((view) => {
              const on = current?.id === view.id;
              return (
                <div
                  key={view.id}
                  className={cn(ROW, "group/view hover:bg-layer-transparent-hover", { "bg-layer-1": on })}
                  data-atlante="sfera-view-row"
                >
                  <button
                    type="button"
                    onClick={() => choose(view)}
                    className="flex h-full min-w-0 flex-1 items-center gap-2 text-left"
                    aria-current={on}
                    data-atlante="sfera-view-choose"
                  >
                    <LayoutIcon layout={view.settings.layout} />
                    <span className="truncate text-primary" title={view.name}>
                      {view.name}
                    </span>
                  </button>
                  <WhoSees view={view} />
                  {!onlyChoose && (
                    <Menu>
                      <MenuTrigger
                        render={
                          <button
                            type="button"
                            className="flex size-6 shrink-0 items-center justify-center rounded-sm text-tertiary hover:bg-layer-1-hover aria-expanded:bg-layer-1-hover"
                            aria-label={t("atlante.sfera.views.options", { name: view.name })}
                            data-atlante="sfera-view-dots"
                          />
                        }
                      >
                        <MoreHorizontalOutline width={14} height={14} />
                      </MenuTrigger>
                      <MenuContent side="bottom" align="end">
                        {view.can_edit && (
                          <MenuItem
                            icon={<EditOutline width={14} height={14} />}
                            label={t("atlante.sfera.views.edit")}
                            onClick={() => {
                              close();
                              sferaViewWindows.open("edit", view);
                            }}
                          />
                        )}
                        <MenuItem
                          icon={<CopyOutline width={14} height={14} />}
                          label={t("atlante.sfera.views.duplicate")}
                          onClick={() => {
                            close();
                            sferaViewWindows.open("copy", view);
                          }}
                        />
                        {view.can_edit && (
                          <MenuItem
                            icon={<DeleteOutline width={14} height={14} />}
                            label={t("atlante.sfera.views.delete")}
                            onClick={() => {
                              close();
                              sferaViewWindows.askDelete(view);
                            }}
                          />
                        )}
                      </MenuContent>
                    </Menu>
                  )}
                  {on && <TickOutline width={14} height={14} className="shrink-0 text-secondary" />}
                </div>
              );
            })}
            {!onlyChoose && (
              <>
                <span className="my-1 border-t border-subtle" />
                {action(<AddOutline width={14} height={14} />, t("atlante.sfera.views.new"), "sfera-view-new", () =>
                  sferaViewWindows.open("new")
                )}
                {action(
                  <CopyOutline width={14} height={14} />,
                  t("atlante.sfera.views.save_as_new"),
                  "sfera-view-save-as",
                  () => sferaViewWindows.open("screen")
                )}
              </>
            )}
          </div>
        </PopoverBody>
      </PopoverContent>
    </Popover>
  );
});

/** The bar "Hai cambiato <vista>" (docs/proposta-bacheca-di-reparto.md, "Se cambi una vista salvata"): as soon as a
 * filter, the columns or the rows are no longer the saved ones. Salva is for who made the view and for the admin;
 * everybody can save the changes as a new view, or go back to the saved one with Annulla. */
export function AtlanteSferaViewChanged(props: {
  view: TAtlanteSferaView;
  saving: boolean;
  onSave: () => void;
  onUndo: () => void;
}) {
  const { view, saving, onSave, onUndo } = props;
  const { t } = useTranslation();
  return (
    <div
      className="flex flex-wrap items-center gap-3 border-b border-subtle bg-accent-subtle px-6 py-2"
      data-atlante="sfera-view-changed"
      role="status"
    >
      <span className="text-body-sm-regular text-secondary">
        {t("atlante.sfera.views.changed")} <b className="font-semibold text-primary">{view.name}</b>
      </span>
      <span className="ml-auto flex items-center gap-2">
        {view.can_edit && (
          <Button
            variant="primary"
            size="sm"
            stretch="auto"
            loading={saving}
            onClick={onSave}
            label={t(saving ? "atlante.sfera.views.saving" : "atlante.sfera.views.save")}
            data-atlante="sfera-view-save"
          />
        )}
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          onClick={() => sferaViewWindows.open("screen")}
          label={t("atlante.sfera.views.save_as_new")}
          data-atlante="sfera-view-changed-save-as"
        />
        <Button
          variant="ghost"
          size="sm"
          stretch="auto"
          onClick={onUndo}
          label={t("atlante.sfera.views.undo_changes")}
          data-atlante="sfera-view-undo"
        />
      </span>
    </div>
  );
}
