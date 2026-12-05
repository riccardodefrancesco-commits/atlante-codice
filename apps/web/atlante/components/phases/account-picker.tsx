/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { useMember } from "@/hooks/store/use-member";
import { teamMemberIds } from "@/atlante/project-account";

/** In the "Nuovo progetto" window: the Account, the person responsible for the tasks (decision of 28 October).
 * Obligatory and never chosen by Atlante: without it the project is not created. Only people of the team,
 * never guests. */
export const AtlanteAccountPicker = observer(function AtlanteAccountPicker({
  value,
  onChange,
  missing,
}: {
  value: string | null;
  onChange: (id: string | null) => void;
  /** The window was sent without an Account: the field says what is missing. */
  missing: boolean;
}) {
  const { t } = useTranslation();
  const {
    workspace: { workspaceMemberIds, getWorkspaceMemberDetails },
  } = useMember();
  const ids = teamMemberIds(workspaceMemberIds ?? [], getWorkspaceMemberDetails);

  return (
    <div className="flex flex-col gap-1" data-atlante="account-picker">
      <div className={cn("flex self-start", { "rounded-md ring-1 ring-danger-strong": missing && !value })}>
        <MemberSelect
          testId="atlante-account-picker"
          value={value}
          // Picking the same person again leaves the choice: the Account can only change, never go.
          onChange={(id) => onChange(id || value)}
          memberIds={ids}
          multiple={false}
          variant="pill-md"
          placeholder={t("atlante.project.account_placeholder")}
          tooltip={{ heading: t("atlante.project.account_label"), emptyContent: t("atlante.project.account_help") }}
        />
      </div>
      {missing && !value && (
        <span className="text-caption-md-regular text-danger-primary" role="alert" data-atlante="account-missing">
          {t("atlante.project.account_missing")}
        </span>
      )}
    </div>
  );
});
