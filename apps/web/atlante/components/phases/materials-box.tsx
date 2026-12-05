/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { HourglassOutline, InboxOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { atlantePhasesService, useAtlanteCanSeePhases, useAtlanteRefreshTask } from "@/atlante/hooks/use-phases";
import { materialsKey } from "@/atlante/store/phase-refresh";
import { dated } from "@/atlante/text";
import type { TAtlanteRow } from "@/atlante/components/task-sheet/row";

type Props = { workspaceSlug: string; projectId: string; issueId: string; disabled: boolean };

/** The client's materials of a task (article 5.4), read once for the box and the row of the panel. */
const useMaterials = ({ workspaceSlug, projectId, issueId }: Props) => {
  const canSee = useAtlanteCanSeePhases(workspaceSlug, projectId);
  return useSWR(canSee && issueId ? materialsKey(issueId) : null, () =>
    atlantePhasesService.getMaterials(workspaceSlug, projectId, issueId)
  );
};

/** Saves "mancano" or "arrivati", then reads back the task: its delivery date waits or starts again. */
const useSaveMaterials = (props: Props) => {
  const { workspaceSlug, projectId, issueId } = props;
  const { t } = useTranslation();
  const { mutate } = useMaterials(props);
  const refreshTask = useAtlanteRefreshTask();
  return async (data: { azione: "mancano"; cosa: string } | { azione: "arrivati" }) => {
    try {
      await mutate(await atlantePhasesService.setMaterials(workspaceSlug, projectId, issueId, data), {
        revalidate: false,
      });
      await refreshTask(workspaceSlug, projectId, issueId);
      return true;
    } catch (error) {
      const message = (error as { error?: string } | undefined)?.error ?? "";
      setToast({ type: "error", title: t("atlante.materials.error"), message });
      return false;
    }
  };
};

/** Design system, table 15, "Materiali mancanti": under the title, while the client's materials are missing. */
export const AtlanteMaterialsBox = observer(function AtlanteMaterialsBox(props: Props) {
  const { t } = useTranslation();
  const { data } = useMaterials(props);
  const save = useSaveMaterials(props);
  const [busy, setBusy] = useState(false);
  const materials = data?.materials;
  if (!materials) return null;
  const values = {
    missing: materials.missing,
    ...dated("date", renderFormattedDate(materials.requested_on) ?? materials.requested_on),
  };

  return (
    <div
      className="my-3 flex flex-col gap-2.5 rounded-lg border border-subtle bg-info-subtle px-4 py-3.5 text-info-primary"
      data-atlante="materials-box"
    >
      <div className="flex items-center gap-2.5">
        <HourglassOutline width={18} height={18} className="shrink-0" />
        <span className="text-body-sm-medium">{t("atlante.materials.title")}</span>
      </div>
      <p className="ml-7 text-body-xs-regular text-secondary">
        {t(materials.stops_deadline ? "atlante.materials.text" : "atlante.materials.text_fixed_date", values)}
      </p>
      {!props.disabled && (
        <div className="ml-7 flex justify-end">
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            loading={busy}
            onClick={async () => {
              setBusy(true);
              await save({ azione: "arrivati" });
              setBusy(false);
            }}
            label={t("atlante.materials.arrived")}
          />
        </div>
      )}
    </div>
  );
});

/** In the panel of the task: what the client still has to send, or the button to write it. */
export const AtlanteMaterialsRow = observer(function AtlanteMaterialsRow(props: Props & { Row?: TAtlanteRow }) {
  const { Row = SidebarPropertyListItem } = props;
  const { t } = useTranslation();
  const { data } = useMaterials(props);
  const save = useSaveMaterials(props);
  const [asking, setAsking] = useState(false);
  const [missing, setMissing] = useState("");
  const [busy, setBusy] = useState(false);
  if (!data) return null;
  const materials = data.materials;

  const send = async () => {
    setBusy(true);
    if (await save({ azione: "mancano", cosa: missing })) {
      setAsking(false);
      setMissing("");
    }
    setBusy(false);
  };

  return (
    <Row icon={InboxOutline} label={t("atlante.materials.row")}>
      {materials ? (
        <span className="flex min-h-7 items-center px-2 py-1 text-body-xs-regular text-secondary">
          {t(
            "atlante.materials.waiting_since",
            dated("date", renderFormattedDate(materials.requested_on) ?? materials.requested_on)
          )}
        </span>
      ) : asking ? (
        <div className="flex w-full flex-col gap-2 py-1" data-atlante="materials-form">
          <input
            className="w-full rounded-md border border-subtle bg-surface-1 px-2 py-1.5 text-body-xs-regular text-primary outline-none focus:border-accent-strong"
            value={missing}
            onChange={(event) => setMissing(event.target.value)}
            placeholder={t("atlante.materials.missing_placeholder")}
            aria-label={t("atlante.materials.missing_label")}
            maxLength={500}
          />
          <div className="flex justify-end gap-2">
            <Button
              variant="secondary"
              size="sm"
              stretch="auto"
              onClick={() => setAsking(false)}
              label={t("atlante.materials.cancel")}
            />
            <Button
              variant="primary"
              size="sm"
              stretch="auto"
              loading={busy}
              disabled={!missing.trim()}
              onClick={() => void send()}
              label={t("atlante.materials.confirm")}
            />
          </div>
        </div>
      ) : (
        <button
          type="button"
          className="flex min-h-7 items-center rounded-sm px-2 py-1 text-body-xs-regular text-placeholder hover:bg-layer-1 hover:text-secondary disabled:cursor-not-allowed"
          onClick={() => setAsking(true)}
          disabled={props.disabled}
          data-atlante="materials-ask"
        >
          {t("atlante.materials.ask")}
        </button>
      )}
    </Row>
  );
});
