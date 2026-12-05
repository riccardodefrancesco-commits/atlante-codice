/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ComponentProps } from "react";
import { observer } from "mobx-react";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { cn } from "@plane/utils";
import { useAtlanteClient, useAtlanteClientsLoader } from "@/atlante/hooks/use-atlante-client";

type Props = {
  clientId: string | null | undefined;
  /** The project of the work item: its client is used while the item's own value is not loaded yet
   * (Plane's answer to a new work item does not carry the client). */
  projectId?: string | null;
  /** "code": only the short code (cards); "name": the full name (table). */
  variant?: "code" | "name";
  className?: string;
};

type TChipProps = ComponentProps<"span"> & {
  client: { code: string; color: string; name?: string };
  /** What it says: the code (cards, calendars, Home) or the name (table). */
  label?: string;
  /** "sm" in the days of the calendars (gen10.py: 18 px), "md" elsewhere (20 px). */
  size?: "sm" | "md";
};

/** The client's code in its color, the same in every view (rule of 22 October): a light background of its
 * color, the dot and the text in its color, no border. One piece for the board card, the calendars and the
 * Home. */
export function ClientCodeChip(props: TChipProps) {
  const { client, label, size = "md", className, ...rest } = props;
  return (
    <span
      {...rest}
      className={cn(
        "inline-flex max-w-full shrink-0 items-center gap-1 truncate rounded-sm font-medium",
        size === "sm" ? "h-[18px] px-[5px] text-[10.5px]" : "h-5 px-1.5 text-11",
        className
      )}
      style={{ color: client.color, backgroundColor: `${client.color}1A` }}
      data-atlante="client-badge"
    >
      <span className="h-1.5 w-1.5 flex-shrink-0 rounded-full" style={{ backgroundColor: client.color }} />
      <span className="truncate">{label ?? client.code}</span>
    </span>
  );
}

/** The client label of a work item: its own client, or its project's. */
export const AtlanteClientBadge = observer(function AtlanteClientBadge(props: Props) {
  const { clientId, projectId, variant = "code", className } = props;
  useAtlanteClientsLoader();
  const { getClientById, getProjectClientId } = useAtlanteClient();
  const client = getClientById(clientId === undefined ? getProjectClientId(projectId) : clientId);
  if (!client) return null;

  return (
    <Tooltip label={client.name}>
      <ClientCodeChip client={client} label={variant === "code" ? client.code : client.name} className={className} />
    </Tooltip>
  );
});
