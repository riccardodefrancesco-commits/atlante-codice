/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Logo } from "@plane/blocks/emoji-icon-picker";
import type { TLogoProps } from "@plane/types";
import { useAtlanteClient, useAtlanteClientsLoader } from "@/atlante/hooks/use-atlante-client";
import { AtlanteClientSymbol } from "./client-mark";

/** The square of a project in the menu (compito 03, pezzo 6): the symbol of its client, or a square in the color of
 * the client with the initial of its name. A project without a client keeps the emoji or the icon chosen in Plane. */
export const AtlanteProjectMark = observer(function AtlanteProjectMark(props: {
  projectId: string;
  logo: TLogoProps | undefined;
  size?: number;
}) {
  const { projectId, logo, size = 16 } = props;
  useAtlanteClientsLoader();
  const { getClientById, getProjectClientId } = useAtlanteClient();
  const client = getClientById(getProjectClientId(projectId));
  if (client) return <AtlanteClientSymbol client={client} size={size} />;
  return logo ? <Logo logo={logo} size={size} /> : null;
});
