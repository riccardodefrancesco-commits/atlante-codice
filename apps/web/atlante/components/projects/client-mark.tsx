/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The logo and the symbol of a client (compito 03, pezzo 6; regole_progetti.LOGO of zeta3-progetti). The logo,
 * horizontal, goes on the cards of the projects; the symbol, square, on the small things: the list of projects, the
 * menu of the projects, the filters. They always sit on the light color of the client, also in the dark theme, so a
 * dark logo does not disappear. Without the symbol: a square in the color of the client with the initial of its
 * name; without the logo: the code of the client on its color.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { API_BASE_URL } from "@plane/constants";
import { cn } from "@plane/utils";
import { useAtlanteClient } from "@/atlante/hooks/use-atlante-client";
import type { TAtlanteClient } from "@/atlante/types";

export type TClientMarkKind = "logo" | "simbolo";
type TClientLike = Pick<TAtlanteClient, "id" | "code" | "name" | "color"> & { images?: TAtlanteClient["images"] };

/** The address of the image, with its version: a new image is read again, the same one stays in the browser. */
export function clientImageUrl(workspaceSlug: string, clientId: string, kind: TClientMarkKind, version: string) {
  return `${API_BASE_URL}/api/atlante/workspaces/${workspaceSlug}/clients/${clientId}/immagini/${kind}/?v=${version}`;
}

/** The light color of the client, the same in both themes: under the logo and the symbol. */
export const lightOf = (color: string) => `color-mix(in srgb, ${color} 12%, white)`;
/** The color of the client in the theme, as the code chips: under the code and the initial. */
export const tintOf = (color: string) => `${color}1F`;

/** The client with its images, from the store when it is there. */
export function useClientWithImages(client: TClientLike | null | undefined): TClientLike | null {
  const { getClientById } = useAtlanteClient();
  if (!client) return null;
  return getClientById(client.id) ?? client;
}

type TSymbolProps = { client: TClientLike | null | undefined; size: number; className?: string };

/** The symbol of the client in a square: 28 px in the list of projects, 16 px in the menu. */
export const AtlanteClientSymbol = observer(function AtlanteClientSymbol(props: TSymbolProps) {
  const { size, className } = props;
  const { workspaceSlug } = useParams();
  const client = useClientWithImages(props.client);
  if (!client) return null;
  const version = client.images?.simbolo;
  const radius = size <= 16 ? 3 : 4;
  if (version)
    return (
      <span
        className={cn("grid shrink-0 place-items-center overflow-hidden", className)}
        style={{ width: size, height: size, borderRadius: radius, backgroundColor: lightOf(client.color) }}
        data-atlante="client-symbol"
      >
        <img
          src={clientImageUrl(workspaceSlug?.toString() ?? "", client.id, "simbolo", version)}
          alt=""
          className="object-contain"
          style={{ width: Math.round(size * 0.76), height: Math.round(size * 0.76) }}
          draggable={false}
        />
      </span>
    );
  return (
    <span
      className={cn("grid shrink-0 place-items-center leading-none font-bold", className)}
      style={{
        width: size,
        height: size,
        borderRadius: radius,
        backgroundColor: tintOf(client.color),
        color: client.color,
        fontSize: Math.max(9, Math.round(size * 0.5)),
      }}
      data-atlante="client-symbol"
      data-initial
    >
      {client.name.trim().charAt(0).toUpperCase()}
    </span>
  );
});

type TCoverProps = {
  client: TClientLike | null | undefined;
  /** The image chosen for the project, if any: it wins over the logo. */
  image: string | null;
  /** The code of the project, for a project without client and image. */
  fallbackCode: string;
  className?: string;
};

/** The top of the card of a project, 88 px: the image of the project, if somebody chose it; otherwise the logo of
 * the client in the middle of its light color; without the logo, the code of the client on its color. Never
 * Plane's photos at random. */
export const AtlanteProjectCover = observer(function AtlanteProjectCover(props: TCoverProps) {
  const { image, fallbackCode, className } = props;
  const { workspaceSlug } = useParams();
  const client = useClientWithImages(props.client);
  const base = cn("relative flex h-[88px] w-full shrink-0 overflow-hidden", className);
  if (image)
    return (
      <div className={base} data-atlante="project-cover" data-cover="image">
        <img src={image} alt="" className="absolute inset-0 h-full w-full object-cover" draggable={false} />
      </div>
    );
  const logo = client?.images?.logo;
  if (client && logo)
    return (
      <div
        className={cn(base, "items-center justify-center px-6")}
        style={{ backgroundColor: lightOf(client.color) }}
        data-atlante="project-cover"
        data-cover="logo"
      >
        <img
          src={clientImageUrl(workspaceSlug?.toString() ?? "", client.id, "logo", logo)}
          alt={client.name}
          className="max-h-11 max-w-full object-contain"
          draggable={false}
        />
      </div>
    );
  return (
    <div
      className={cn(base, "items-end px-3 pb-2.5", !client && "bg-layer-3")}
      style={client ? { backgroundColor: tintOf(client.color) } : undefined}
      data-atlante="project-cover"
      data-cover="code"
    >
      <span
        className={cn("text-[28px] leading-none font-bold tracking-[0.02em] opacity-90", !client && "text-tertiary")}
        style={client ? { color: client.color } : undefined}
      >
        {client?.code ?? fallbackCode}
      </span>
    </div>
  );
});
