/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import type { IWorkspaceMemberInvitation } from "@plane/types";
// components
import { LogoSpinner } from "@/components/common/logo-spinner";
import { WorkspaceLogo } from "@/components/workspace/logo";
// helpers
import { EAuthModes, EAuthSteps } from "@/helpers/authentication.helper";
// services
import { WorkspaceService } from "@/services/workspace.service";

type TAuthHeader = {
  workspaceSlug: string | undefined;
  invitationId: string | undefined;
  invitationEmail: string | undefined;
  authMode: EAuthModes;
  currentAuthStep: EAuthSteps;
};

const Titles = {
  [EAuthModes.SIGN_IN]: {
    [EAuthSteps.EMAIL]: {
      // ATLANTE: in Italian
      header: "Lavora in tutte le dimensioni.",
      // ATLANTE: in Italian
      subHeader: "Bentornato in Atlante.",
    },
    [EAuthSteps.PASSWORD]: {
      // ATLANTE: in Italian
      header: "Lavora in tutte le dimensioni.",
      // ATLANTE: in Italian
      subHeader: "Bentornato in Atlante.",
    },
    [EAuthSteps.UNIQUE_CODE]: {
      // ATLANTE: in Italian
      header: "Lavora in tutte le dimensioni.",
      // ATLANTE: in Italian
      subHeader: "Bentornato in Atlante.",
    },
  },
  [EAuthModes.SIGN_UP]: {
    [EAuthSteps.EMAIL]: {
      // ATLANTE: in Italian
      header: "Lavora in tutte le dimensioni.",
      // ATLANTE: in Italian
      subHeader: "Crea il tuo account Atlante.",
    },
    [EAuthSteps.PASSWORD]: {
      // ATLANTE: in Italian
      header: "Lavora in tutte le dimensioni.",
      // ATLANTE: in Italian
      subHeader: "Crea il tuo account Atlante.",
    },
    [EAuthSteps.UNIQUE_CODE]: {
      // ATLANTE: in Italian
      header: "Lavora in tutte le dimensioni.",
      // ATLANTE: in Italian
      subHeader: "Crea il tuo account Atlante.",
    },
  },
};

const workSpaceService = new WorkspaceService();

export const AuthHeader = observer(function AuthHeader(props: TAuthHeader) {
  const { workspaceSlug, invitationId, invitationEmail, authMode, currentAuthStep } = props;
  // plane imports
  const { t } = useTranslation();

  const { data: invitation, isLoading } = useSWR(
    workspaceSlug && invitationId ? `WORKSPACE_INVITATION_${workspaceSlug}_${invitationId}` : null,
    async () => workspaceSlug && invitationId && workSpaceService.getWorkspaceInvitation(workspaceSlug, invitationId),
    {
      revalidateOnFocus: false,
      shouldRetryOnError: false,
    }
  );

  const getHeaderSubHeader = (
    step: EAuthSteps,
    mode: EAuthModes,
    invitation: IWorkspaceMemberInvitation | undefined,
    email: string | undefined
  ) => {
    if (invitation && email && invitation.email === email && invitation.workspace) {
      const workspace = invitation.workspace;
      return {
        header: (
          <div className="relative inline-flex items-center gap-2">
            {t("common.join")}{" "}
            <WorkspaceLogo logo={workspace?.logo_url} name={workspace?.name} classNames="size-9 flex-shrink-0" />{" "}
            {workspace.name}
          </div>
        ),
        // ATLANTE: in italiano
        subHeader: mode == EAuthModes.SIGN_UP ? t("atlante.auth.invited_sign_up") : t("atlante.auth.invited_sign_in"),
      };
    }

    // ATLANTE: Atlante's titles in Italian, instead of Plane's (Titles above)
    void Titles[mode][step];
    return mode === EAuthModes.SIGN_UP
      ? { header: t("atlante.auth.sign_up_header"), subHeader: t("atlante.auth.subheader") }
      : { header: t("atlante.auth.sign_in_header"), subHeader: t("atlante.auth.subheader") };
  };

  const { header, subHeader } = getHeaderSubHeader(currentAuthStep, authMode, invitation || undefined, invitationEmail);

  if (isLoading)
    return (
      <div className="flex h-full w-full items-center justify-center">
        <LogoSpinner />
      </div>
    );

  return <AuthHeaderBase subHeader={subHeader} header={header} />;
});

type TAuthHeaderBase = {
  header: React.ReactNode;
  subHeader: string;
};

export function AuthHeaderBase(props: TAuthHeaderBase) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-h4-semibold text-primary">{props.header}</span>
      <span className="text-h4-semibold text-placeholder">{props.subHeader}</span>
    </div>
  );
}
