/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Dialog, DialogContent } from "@makeplane/propel/components/dialog";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { AtlanteClientBadge } from "@/atlante/components/client-badge";
import type { TAtlanteCopyTargets } from "@/atlante/duplicate";
import { atlanteDuplicateService } from "@/atlante/services/duplicate.service";

/** "Duplica in un altro progetto" (compito 03, pezzo 8): the projects with the same kind of work where the person
 * can create tasks. One click on a project makes the copy there, in its first phase, with the people of its roles;
 * the notice then has Apri and Annulla, as for "Duplica". */
export const AtlanteOtherProjectDialog = observer(function AtlanteOtherProjectDialog(props: {
  issue: TIssue;
  onPick: (projectId: string) => void;
  onClose: () => void;
}) {
  const { issue, onPick, onClose } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { data, error, isLoading } = useSWR<TAtlanteCopyTargets>(
    slug && issue.project_id ? `ATLANTE_DUPLICATE_TARGETS_${slug}_${issue.id}` : null,
    () => atlanteDuplicateService.targets(slug, issue.project_id ?? "", issue.id),
    { revalidateOnFocus: false }
  );
  const projects = data?.projects ?? [];

  return (
    <Dialog
      open
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent size="sm">
        <div className="flex flex-col gap-3 p-5" data-atlante="duplicate-picker">
          <div className="flex flex-col gap-1">
            <h3 className="text-18 font-medium text-secondary">{t("atlante.duplicate.picker_title")}</h3>
            <p className="text-body-xs-regular text-tertiary">{t("atlante.duplicate.picker_text")}</p>
          </div>
          <span className="text-caption-md-semibold text-tertiary">
            {data?.kind ? t("atlante.duplicate.picker_kind", { kind: data.kind }) : t("atlante.duplicate.picker_any")}
          </span>
          {isLoading ? (
            <span className="py-3 text-body-xs-regular text-tertiary">{t("atlante.duplicate.picker_loading")}</span>
          ) : error ? (
            <span className="py-3 text-body-xs-regular text-danger-primary" role="alert">
              {t("atlante.duplicate.picker_error")}
            </span>
          ) : projects.length === 0 ? (
            <span className="py-3 text-body-xs-regular text-tertiary" data-atlante="duplicate-picker-empty">
              {t("atlante.duplicate.picker_empty")}
            </span>
          ) : (
            <ul className="-mx-2 flex max-h-72 flex-col overflow-y-auto">
              {projects.map((project) => (
                <li key={project.id}>
                  <button
                    type="button"
                    className="flex w-full items-center gap-2.5 rounded-md px-2 py-2 text-left text-body-xs-medium text-primary hover:bg-layer-transparent-hover"
                    onClick={() => {
                      onClose();
                      onPick(project.id);
                    }}
                    data-atlante="duplicate-picker-project"
                  >
                    <AtlanteClientBadge clientId={project.client_id} projectId={project.id} />
                    <span className="min-w-0 flex-1 truncate">{project.name}</span>
                    <span className="shrink-0 text-caption-md-regular text-tertiary">{project.identifier}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="flex items-center justify-end gap-2 border-t-[0.5px] border-subtle px-5 py-4">
          <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("atlante.duplicate.close")} />
        </div>
      </DialogContent>
    </Dialog>
  );
});
