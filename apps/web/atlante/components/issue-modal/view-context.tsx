/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { createContext, useContext, useEffect, useRef } from "react";
import { observer } from "mobx-react";
import { useFormContext } from "react-hook-form";
import { InfoOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { TIssue } from "@plane/types";
import { useAtlanteClient } from "@/atlante/hooks/use-atlante-client";
import type { TAtlantePhaseColumn } from "@/atlante/types";

/** A task made from a view of the Sfera (compito 03, pezzo 9; docs/proposta-bacheca-di-reparto.md, "Creare una task
 * dalla Sfera o da Produzione video"): what Plane's window "Nuova task" needs to know. */
export type TAtlanteViewTask = {
  /** The name of the view the task is made from ("Produzione video"), or of the Sfera. */
  viewName: string;
  /** The kind of work the view has chosen: the task takes it. */
  workType: string | null;
  /** The client, when the view has only one. */
  clientId: string | null;
  /** With the + of a column by phase: the task is born in that phase. */
  phase: TAtlantePhaseColumn | null;
  /** The state of that phase in a project. */
  stateOf: (projectId: string) => string | undefined;
  /** More than one project can take the task: the person chooses, none is chosen for them. */
  mustChoose: boolean;
};

const AtlanteViewTaskContext = createContext<TAtlanteViewTask | null>(null);
export const AtlanteViewTaskProvider = AtlanteViewTaskContext.Provider;

/** For Plane's window "Nuova task": null when it is not opened from a view of the Sfera. */
export const useAtlanteViewTask = () => useContext(AtlanteViewTaskContext);

/** For Plane's window (base.tsx): the project it opens with. */
export { firstProjectOfViewTask } from "@/atlante/sfera-views";

/** Next to the choice of the project, while none is chosen: "obbligatorio". */
export function AtlanteViewTaskRequired({ projectId }: { projectId: string | null | undefined }) {
  const view = useAtlanteViewTask();
  const { t } = useTranslation();
  if (!view || projectId) return null;
  return (
    <span className="pl-1 text-caption-md-regular text-danger-primary" data-atlante="view-task-required">
      {t("atlante.sfera.views.task.required")}
    </span>
  );
}

/** The row that says what the task takes from the view, inside Plane's form: "Da Produzione video: tipo di lavoro
 * Video e fase Girato. Scegli il progetto: senza progetto la task non si crea." When the project is chosen, the task
 * gets the phase of the column in that project (the person can still change it before creating the task). */
export const AtlanteViewTaskNote = observer(function AtlanteViewTaskNote() {
  const view = useAtlanteViewTask();
  const { t } = useTranslation();
  const { getClientById } = useAtlanteClient();
  const { watch, setValue } = useFormContext<TIssue>();
  const projectId = watch("project_id");
  const stateId = watch("state_id");
  // The project the phase was given for: after that the choice of the phase is the person's.
  const given = useRef<string | null>(null);
  const target = view?.phase && projectId ? view.stateOf(projectId) : undefined;
  useEffect(() => {
    if (!projectId || !target || given.current === projectId) return;
    if (stateId === target) {
      given.current = projectId;
      return;
    }
    // Plane empties the phase when the project changes, in the same turn and after this: the phase is put a moment
    // later, and again until it stays.
    const timer = window.setTimeout(() => setValue("state_id", target, { shouldDirty: true }), 0);
    return () => window.clearTimeout(timer);
  }, [projectId, stateId, target, setValue]);
  if (!view) return null;
  const type = view.workType ? t(`atlante.work_types.${view.workType}`) : "";
  const client = view.clientId ? (getClientById(view.clientId)?.name ?? "") : "";
  const params = { view: view.viewName, type, phase: view.phase?.name ?? "" };
  const from =
    view.workType && view.phase
      ? t("atlante.sfera.views.task.from_type_phase", params)
      : view.workType
        ? t("atlante.sfera.views.task.from_type", params)
        : view.phase
          ? t("atlante.sfera.views.task.from_phase", params)
          : "";
  const pieces = [
    from,
    client ? t("atlante.sfera.views.task.from_client", { client }) : "",
    // With the columns by moment the task starts from the first phase of the template of the project chosen.
    view.phase ? "" : t("atlante.sfera.views.task.first_phase"),
    projectId ? "" : t("atlante.sfera.views.task.choose"),
    view.workType ? t("atlante.sfera.views.task.only_type", { type }) : t("atlante.sfera.views.task.only_yours"),
  ].filter(Boolean);
  return (
    <p
      className="mx-5 mb-3 flex items-start gap-2 rounded-md bg-accent-subtle px-3 py-2.5 text-body-xs-regular text-secondary"
      data-atlante="view-task-note"
    >
      <InfoOutline width={14} height={14} className="mt-0.5 shrink-0 text-accent-primary" />
      <span>
        {pieces.slice(0, -1).join(" ")}
        <span className="block pt-0.5 text-caption-md-regular text-tertiary">{pieces.at(-1)}.</span>
      </span>
    </p>
  );
});
