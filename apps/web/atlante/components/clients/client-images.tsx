/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * "Logo e simbolo" in the client sheet, section Dati (compito 03, pezzo 6; regole_progetti.LOGO of zeta3-progetti):
 * the logo, horizontal, for the cards of the projects; the symbol, square, for the small things. A preview shows the
 * three sizes at once (card 88 px, list 28 px, menu 16 px). If the client has only the logo, the symbol is cut out of
 * it with the square. Admins, project managers and the Account of the client load them.
 */

import { useEffect, useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { ConfirmDialog } from "@plane/blocks/dialog";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { useUser } from "@/hooks/store/user";
import { useAtlanteClient } from "@/atlante/hooks/use-atlante-client";
import { useAtlanteSferaAccess } from "@/atlante/hooks/use-sfera-access";
import { AtlanteClientService } from "@/atlante/services/client.service";
import type { TAtlanteClient } from "@/atlante/types";
import {
  AtlanteClientSymbol,
  AtlanteProjectCover,
  clientImageUrl,
  lightOf,
} from "@/atlante/components/projects/client-mark";

const service = new AtlanteClientService();
const ACCEPT = "image/png,image/jpeg,image/webp,image/svg+xml";
type TKind = "logo" | "simbolo";
/** The symbol cut out of the logo: a square of 256 px, enough for every size where it shows. */
const SYMBOL_SIDE = 256;

/** Who loads them, as on the server (client_images.can_set): admins, project managers and the client's Account. */
function useCanSetImages(workspaceSlug: string, client: TAtlanteClient) {
  const { data: currentUser } = useUser();
  const canSee = useAtlanteSferaAccess(workspaceSlug);
  return !!canSee || (!!currentUser?.id && client.internal_contact === currentUser.id);
}

function errorText(error: unknown, fallback: string) {
  const text = (error as { error?: string } | undefined)?.error;
  return typeof text === "string" ? text : fallback;
}

type TCut = { x: number; y: number; side: number };

/** The square over the logo: it moves with the mouse or the finger, its size with the slider. */
const CutDialog = observer(function CutDialog(props: {
  workspaceSlug: string;
  client: TAtlanteClient;
  isOpen: boolean;
  onClose: () => void;
  onSaved: (images: NonNullable<TAtlanteClient["images"]>) => void;
}) {
  const { workspaceSlug, client, isOpen, onClose, onSaved } = props;
  const { t } = useTranslation();
  const [source, setSource] = useState<string | null>(null);
  const [size, setSize] = useState<{ width: number; height: number } | null>(null);
  const [cut, setCut] = useState<TCut | null>(null);
  const [saving, setSaving] = useState(false);
  const image = useRef<HTMLImageElement>(null);
  const drag = useRef<{ startX: number; startY: number; from: TCut } | null>(null);
  const version = client.images?.logo;

  useEffect(() => {
    if (!isOpen || !version) return;
    let gone = false;
    // A data: address, not a blob: one (security reviewer, piece 6): it has no origin of its own, so an SVG opened by
    // itself cannot run anything with the session of the team.
    service
      .getClientImage(workspaceSlug, client.id, "logo", version)
      .then((blob) => {
        const reader = new FileReader();
        reader.addEventListener("load", () => {
          if (!gone && typeof reader.result === "string") setSource(reader.result);
        });
        reader.readAsDataURL(blob);
        return reader;
      })
      .catch(() => setSource(null));
    return () => {
      gone = true;
      setSource(null);
      setSize(null);
      setCut(null);
    };
  }, [isOpen, version, workspaceSlug, client.id]);

  const shown = image.current?.getBoundingClientRect();
  const scale = size && shown ? shown.width / size.width : 1;
  const smallest = size ? Math.min(size.width, size.height) : 1;
  const limit = (next: TCut): TCut => {
    if (!size) return next;
    const side = Math.max(smallest * 0.1, Math.min(next.side, smallest));
    return {
      side,
      x: Math.max(0, Math.min(next.x, size.width - side)),
      y: Math.max(0, Math.min(next.y, size.height - side)),
    };
  };
  const onLoad = () => {
    const element = image.current;
    if (!element) return;
    const width = element.naturalWidth || 300;
    const height = element.naturalHeight || 150;
    setSize({ width, height });
    // A horizontal logo has its mark on the left, most of the times: the square starts there.
    const side = Math.min(width, height);
    setCut({ x: 0, y: (height - side) / 2, side });
  };
  const onPointerDown = (event: ReactPointerEvent<HTMLSpanElement>) => {
    if (!cut) return;
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = { startX: event.clientX, startY: event.clientY, from: cut };
  };
  const onPointerMove = (event: ReactPointerEvent<HTMLSpanElement>) => {
    if (!drag.current) return;
    const { startX, startY, from } = drag.current;
    setCut(
      limit({ ...from, x: from.x + (event.clientX - startX) / scale, y: from.y + (event.clientY - startY) / scale })
    );
  };
  const save = () => {
    const element = image.current;
    if (!element || !cut) return;
    setSaving(true);
    const canvas = document.createElement("canvas");
    canvas.width = SYMBOL_SIDE;
    canvas.height = SYMBOL_SIDE;
    canvas.getContext("2d")?.drawImage(element, cut.x, cut.y, cut.side, cut.side, 0, 0, SYMBOL_SIDE, SYMBOL_SIDE);
    canvas.toBlob((blob) => {
      if (!blob) {
        setSaving(false);
        return;
      }
      service
        .putClientImage(workspaceSlug, client.id, "simbolo", blob, "simbolo.png")
        .then((answer) => {
          onSaved(answer.immagini);
          onClose();
          return answer;
        })
        .catch((error) =>
          setToast({ type: "error", title: t("atlante.client.images.error"), message: errorText(error, "") })
        )
        .finally(() => setSaving(false));
    }, "image/png");
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{t("atlante.client.images.cut_title")}</DialogTitle>
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4" data-atlante="client-symbol-cut">
              <p className="text-body-xs-regular text-tertiary">{t("atlante.client.images.cut_hint")}</p>
              <div
                className="relative grid min-h-[180px] place-items-center rounded-md p-4"
                style={{ backgroundColor: lightOf(client.color) }}
              >
                {source && (
                  // The dark part stays inside the image, around the square (prova del pezzo 6).
                  <span className="relative inline-block overflow-hidden">
                    <img
                      ref={image}
                      src={source}
                      alt={client.name}
                      onLoad={onLoad}
                      className="block max-h-[220px] max-w-[440px] select-none"
                      draggable={false}
                    />
                    {cut && shown && (
                      <span
                        role="slider"
                        tabIndex={0}
                        aria-label={t("atlante.client.images.cut_square")}
                        aria-valuemin={0}
                        aria-valuemax={Math.round(size?.width ?? 0)}
                        aria-valuenow={Math.round(cut.x)}
                        onPointerDown={onPointerDown}
                        onPointerMove={onPointerMove}
                        onPointerUp={() => (drag.current = null)}
                        className="absolute cursor-move rounded-sm border-2 border-accent-strong shadow-[0_0_0_9999px_rgba(0,0,0,0.45)]"
                        style={{
                          left: cut.x * scale,
                          top: cut.y * scale,
                          width: cut.side * scale,
                          height: cut.side * scale,
                        }}
                        data-atlante="client-symbol-square"
                      />
                    )}
                  </span>
                )}
              </div>
              {cut && (
                <label className="flex items-center gap-3 text-body-xs-regular text-secondary">
                  {t("atlante.client.images.cut_size")}
                  <input
                    type="range"
                    min={10}
                    max={100}
                    value={Math.round((100 * cut.side) / smallest)}
                    onChange={(event) => setCut(limit({ ...cut, side: (smallest * Number(event.target.value)) / 100 }))}
                    className="flex-1"
                  />
                </label>
              )}
              <div className="flex justify-end gap-2">
                <Button variant="secondary" size="md" stretch="auto" label={t("common.cancel")} onClick={onClose} />
                <Button
                  variant="primary"
                  size="md"
                  stretch="auto"
                  label={t("atlante.client.images.cut_save")}
                  loading={saving}
                  disabled={!cut || saving}
                  onClick={save}
                />
              </div>
            </div>
          </DialogBody>
        </DialogMain>
      </DialogContent>
    </Dialog>
  );
});

/** The logo and the symbol, with "Cambia · Togli" or "Carica", and the preview of the three sizes. */
export const AtlanteClientImages = observer(function AtlanteClientImages(props: {
  workspaceSlug: string;
  client: TAtlanteClient;
}) {
  const { workspaceSlug, client } = props;
  const { t } = useTranslation();
  const { setClientImages } = useAtlanteClient();
  const canSet = useCanSetImages(workspaceSlug, client);
  const [cutting, setCutting] = useState(false);
  const [busy, setBusy] = useState<TKind | null>(null);
  // "Togli" asks first (coerenza.md, lista di controllo, punto 4).
  const [removing, setRemoving] = useState<TKind | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const picking = useRef<TKind>("logo");
  const images = client.images ?? {};

  const keep = (next: NonNullable<TAtlanteClient["images"]>) => {
    setClientImages(client.id, next);
    return next;
  };
  const failed = (error: unknown) =>
    setToast({ type: "error", title: t("atlante.client.images.error"), message: errorText(error, "") });
  const choose = (kind: TKind) => {
    picking.current = kind;
    picker.current?.click();
  };
  const upload = (file: File | undefined) => {
    if (!file) return;
    const kind = picking.current;
    setBusy(kind);
    service
      .putClientImage(workspaceSlug, client.id, kind, file, file.name)
      .then((answer) => keep(answer.immagini))
      .catch(failed)
      .finally(() => setBusy(null));
  };
  const remove = async (kind: TKind) => {
    setBusy(kind);
    try {
      keep((await service.removeClientImage(workspaceSlug, client.id, kind)).immagini);
      setRemoving(null);
    } catch (error) {
      failed(error);
    } finally {
      setBusy(null);
    }
  };
  const link = (label: string, action: () => void, name: string) => (
    <button
      type="button"
      onClick={action}
      disabled={!!busy}
      className="text-caption-md-medium text-accent-primary hover:underline disabled:opacity-50"
      data-atlante={name}
    >
      {label}
    </button>
  );
  const actions = (kind: TKind) => {
    if (!canSet) return null;
    const there = !!images[kind];
    return (
      <span className="flex items-center gap-1.5">
        {there ? (
          <>
            {link(t("atlante.client.images.change"), () => choose(kind), `client-${kind}-change`)}
            <span className="text-placeholder">·</span>
            {link(t("atlante.client.images.remove"), () => setRemoving(kind), `client-${kind}-remove`)}
          </>
        ) : (
          <>
            {kind === "simbolo" &&
              images.logo &&
              link(t("atlante.client.images.cut"), () => setCutting(true), "client-simbolo-cut")}
            {kind === "simbolo" && images.logo && <span className="text-placeholder">·</span>}
            {link(t("atlante.client.images.upload"), () => choose(kind), `client-${kind}-upload`)}
          </>
        )}
      </span>
    );
  };
  const box = (kind: TKind) => {
    const version = images[kind];
    const wide = kind === "logo";
    return (
      <span
        className={cn(
          "grid shrink-0 place-items-center overflow-hidden rounded-md border border-dashed border-subtle-1",
          wide ? "h-16 w-36" : "h-16 w-16"
        )}
        style={{ backgroundColor: lightOf(client.color) }}
      >
        {version ? (
          <img
            src={clientImageUrl(workspaceSlug, client.id, kind, version)}
            alt={kind === "logo" ? client.name : ""}
            className={cn("object-contain", wide ? "max-h-10 max-w-[120px]" : "size-10")}
          />
        ) : (
          <span className="text-caption-sm-regular text-tertiary">
            {kind === "logo" ? t("atlante.client.images.no_logo") : t("atlante.client.images.no_symbol")}
          </span>
        )}
      </span>
    );
  };

  return (
    <section className="rounded-md border border-subtle p-4 lg:col-span-2" data-atlante="client-images">
      <h4 className="mb-3 text-13 font-semibold text-secondary">{t("atlante.client.images.title")}</h4>
      <input
        ref={picker}
        type="file"
        accept={ACCEPT}
        className="hidden"
        onChange={(event) => {
          upload(event.target.files?.[0]);
          event.target.value = "";
        }}
      />
      <div className="flex flex-col gap-5 lg:flex-row">
        <div className="flex flex-col gap-3 lg:w-[360px]">
          {(["logo", "simbolo"] as TKind[]).map((kind) => (
            <div key={kind} className="flex items-center gap-3" data-atlante={`client-${kind}`}>
              {box(kind)}
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="text-body-xs-medium text-primary">
                  {kind === "logo" ? t("atlante.client.images.logo") : t("atlante.client.images.symbol")}
                </span>
                <span className="text-caption-md-regular text-tertiary">
                  {kind === "logo" ? t("atlante.client.images.logo_hint") : t("atlante.client.images.symbol_hint")}
                </span>
                {actions(kind)}
              </span>
            </div>
          ))}
          {!canSet && <span className="text-caption-md-regular text-tertiary">{t("atlante.client.images.who")}</span>}
        </div>
        <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-3" data-atlante="client-images-preview">
          <span className="flex flex-col gap-1.5">
            <span className="text-caption-sm-medium text-tertiary">{t("atlante.client.images.card_size")}</span>
            <span className="overflow-hidden rounded-md border border-subtle">
              <AtlanteProjectCover client={client} image={null} fallbackCode={client.code} />
            </span>
          </span>
          <span className="flex flex-col gap-1.5">
            <span className="text-caption-sm-medium text-tertiary">{t("atlante.client.images.list_size")}</span>
            <span className="flex h-11 items-center gap-2.5 rounded-md border border-subtle px-2.5 text-body-xs-medium">
              <AtlanteClientSymbol client={client} size={28} />
              <span className="truncate">{client.name}</span>
            </span>
          </span>
          <span className="flex flex-col gap-1.5">
            <span className="text-caption-sm-medium text-tertiary">{t("atlante.client.images.menu_size")}</span>
            <span className="flex h-8 items-center gap-1.5 rounded-md bg-layer-1 px-2 text-13 font-medium text-secondary">
              <AtlanteClientSymbol client={client} size={16} />
              <span className="truncate">{client.name}</span>
            </span>
          </span>
        </div>
      </div>
      <ConfirmDialog
        isOpen={!!removing}
        handleClose={() => setRemoving(null)}
        handleSubmit={() => (removing ? remove(removing) : undefined)}
        isSubmitting={!!busy}
        variant="danger"
        title={t(
          removing === "logo"
            ? "atlante.client.images.remove_confirm.title_logo"
            : "atlante.client.images.remove_confirm.title_symbol",
          { name: client.name }
        )}
        content={t(
          removing === "logo"
            ? "atlante.client.images.remove_confirm.description_logo"
            : "atlante.client.images.remove_confirm.description_symbol"
        )}
        primaryButtonText={{
          default: t("atlante.client.images.remove_confirm.confirm"),
          loading: t("atlante.client.images.remove_confirm.confirming"),
        }}
        secondaryButtonText={t("common.cancel")}
      />
      <CutDialog
        workspaceSlug={workspaceSlug}
        client={client}
        isOpen={cutting}
        onClose={() => setCutting(false)}
        onSaved={keep}
      />
    </section>
  );
});
