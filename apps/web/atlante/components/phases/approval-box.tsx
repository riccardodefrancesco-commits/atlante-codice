/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR, { mutate as revalidate } from "swr";
import { Button } from "@makeplane/propel/components/button";
import {
  AttachOutline,
  ChatOutline,
  CloseCircleOutline,
  InfoOutline,
  TickOutline,
  WarningCircleOutline,
} from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { cn, renderFormattedDate } from "@plane/utils";
import { atlantePhasesService, useAtlanteCanSeePhases, useAtlanteRefreshTask } from "@/atlante/hooks/use-phases";
import { approvalKey, reviewsKey } from "@/atlante/store/phase-refresh";
import { AtlanteMaterialsBox } from "@/atlante/components/phases/materials-box";
import { MarkedImagePicker, useMarkedImage } from "@/atlante/components/phases/reviews-section";
import { TYPED_REFERENCES, referenceText } from "@/atlante/reviews";
import type { TAtlanteApproval, TAtlanteNewCorrection } from "@/atlante/types";
import { adKey, dated } from "@/atlante/text";

type Tone = "info" | "warning" | "success" | "danger";

/** A correction written while recording the client's changes, before it is saved. */
type TAskedRow = TAtlanteNewCorrection & { key: string; image?: string };

const TONES: Record<Tone, string> = {
  info: "bg-info-subtle text-info-primary",
  warning: "bg-warning-subtle text-warning-primary",
  success: "bg-success-subtle text-success-primary",
  danger: "bg-danger-subtle text-danger-primary",
};

type TBox = {
  tone: Tone;
  title: string;
  text: string;
  quote?: string;
  badge?: boolean;
  /** What the team can do: send it, record the client's answer, confirm the silent consent. */
  action?: "send" | "answer" | "confirm";
};

/** Which box, with which words (design system, table 15, updated by Rick on 22 October). */
function useBoxContent(approval: TAtlanteApproval): TBox {
  const { t } = useTranslation();
  const date = (value: string | null) => (value ? (renderFormattedDate(value) ?? value) : "");
  const client = approval.client_name ?? t("atlante.approval.the_client");
  const phase = approval.next_state_name ?? approval.approve_to ?? "";
  // The rounds of the contract are all used: the next request for changes is paid.
  const lastRound = approval.used >= approval.included;

  if (approval.status === "approvata")
    return {
      tone: "success",
      title: t("atlante.approval.approved_title"),
      text: t("atlante.approval.approved_text", {
        client,
        who: approval.decided_by ?? "",
        ...dated("date", date(approval.decided_at)),
        phase,
      }),
    };
  if (approval.status === "approvata_auto")
    return {
      tone: "success",
      title: t("atlante.approval.silent_done_title"),
      text: t("atlante.approval.silent_done_text", {
        who: approval.decided_by ?? "",
        ...dated("date", date(approval.decided_at)),
        phase,
      }),
    };
  if (approval.status === "modifiche") {
    const next = approval.used; // this request is already counted
    const rounds = !approval.counts_round
      ? t("atlante.approval.changes_micro")
      : next <= approval.included
        ? t("atlante.approval.changes_round", { next, included: approval.included })
        : t("atlante.approval.changes_extra", { number: next - approval.included, included: approval.included });
    return {
      tone: "warning",
      title: t("atlante.approval.changes_title"),
      text: t("atlante.approval.changes_text", {
        who: approval.decided_by ?? "",
        ...dated("date", date(approval.decided_at)),
        rounds,
        phase,
      }),
      quote: approval.note,
    };
  }
  if (approval.status === "da_inviare")
    return {
      tone: "info",
      title: t("atlante.approval.ready_title"),
      text: t(approval.consent ? "atlante.approval.ready_text_consent" : "atlante.approval.ready_text", {
        for: approval.client_name ? t("atlante.approval.for_named", { client: approval.client_name }) : "",
      }),
      action: "send",
    };
  if (approval.to_confirm)
    return {
      tone: "warning",
      title: t("atlante.approval.silent_title"),
      text: t("atlante.approval.silent_text", { phase }),
      action: "confirm",
    };
  if (approval.consent)
    return {
      tone: "info",
      title: t("atlante.approval.consent_title"),
      text: approval.late
        ? t("atlante.approval.consent_late")
        : t("atlante.approval.consent_text", dated("sent", date(approval.sent_on))),
      badge: true,
      action: "answer",
    };
  if (lastRound)
    return {
      tone: "danger",
      title: t("atlante.approval.rounds_over_title"),
      text: t("atlante.approval.rounds_over_text", {
        with: approval.client_name
          ? t("atlante.approval.with_named", { client: approval.client_name })
          : t("atlante.approval.with_client"),
        included: approval.included,
      }),
      badge: true,
      action: "answer",
    };
  if (approval.reminder_day)
    return {
      tone: "warning",
      title:
        approval.days_left === 1
          ? t("atlante.approval.reminder_title_one")
          : t("atlante.approval.reminder_title", { days: Math.max(approval.days_left ?? 0, 0) }),
      text: t("atlante.approval.reminder_text", {
        ...dated("reminder", date(approval.reminder_on)),
        ...dated("due", date(approval.due_on)),
        ...dated("after", date(approval.approved_from)),
      }),
      badge: true,
      action: "answer",
    };
  return {
    tone: "info",
    title: t("atlante.approval.waiting_title"),
    text: t("atlante.approval.waiting_text", {
      to: approval.client_name
        ? t(adKey("atlante.approval.to_named", approval.client_name), { client: approval.client_name })
        : t("atlante.approval.to_client"),
      ...dated("sent", date(approval.sent_on)),
      who: approval.sent_by ?? "",
      ...dated("due", date(approval.due_on)),
    }),
    badge: true,
    action: "answer",
  };
}

const ICONS: Record<Tone, typeof InfoOutline> = {
  info: InfoOutline,
  warning: WarningCircleOutline,
  success: TickOutline,
  danger: WarningCircleOutline,
};

type Props = { workspaceSlug: string; projectId: string; issueId: string; disabled: boolean };

/** Under the title of the task, above the description, the boxes of table 15: the client's materials
 * still missing (release 0.4), then what the client is doing with the work and the buttons to record the
 * answer until the portal (assaggio F). */
export const AtlanteApprovalBox = observer(function AtlanteApprovalBox(props: Props) {
  const { workspaceSlug, projectId, issueId } = props;
  const canSee = useAtlanteCanSeePhases(workspaceSlug, projectId);
  const { data, mutate } = useSWR(canSee && issueId ? approvalKey(issueId) : null, () =>
    atlantePhasesService.getApproval(workspaceSlug, projectId, issueId)
  );
  const approval = data?.approval;
  return (
    <>
      <AtlanteMaterialsBox {...props} />
      {approval?.visible && (
        <ApprovalContent
          {...props}
          approval={approval}
          onAnswered={(next) => void mutate(next, { revalidate: false })}
        />
      )}
    </>
  );
});

function ApprovalContent({
  workspaceSlug,
  projectId,
  issueId,
  disabled,
  approval,
  onAnswered,
}: Props & { approval: TAtlanteApproval; onAnswered: (next: { approval: TAtlanteApproval | null }) => void }) {
  const { t } = useTranslation();
  const refreshTask = useAtlanteRefreshTask();
  const content = useBoxContent(approval);
  const [asking, setAsking] = useState(false);
  const [note, setNote] = useState("");
  const [counts, setCounts] = useState(true);
  const [rows, setRows] = useState<TAskedRow[]>([]);
  const [busy, setBusy] = useState(false);
  const tone = asking ? "warning" : content.tone;
  const Icon = asking || (tone === "warning" && approval.status === "modifiche") ? ChatOutline : ICONS[tone];

  const answer = async (esito: "inviata" | "approvata" | "modifiche" | "silenzio_assenso") => {
    setBusy(true);
    try {
      const next = await atlantePhasesService.answerApproval(workspaceSlug, projectId, issueId, {
        esito,
        nota: note,
        conta: counts,
        correzioni: esito === "modifiche" ? rows.map(({ key: _key, image: _image, ...row }) => row) : undefined,
      });
      onAnswered(next);
      setAsking(false);
      // The form starts empty the next time: not with the words of the request before (prova del 15 novembre,
      // segnalazione 6).
      setNote("");
      setCounts(true);
      setRows([]);
      await refreshTask(workspaceSlug, projectId, issueId);
      // The client's changes open a round in the Revisioni section.
      if (esito === "modifiche") void revalidate(reviewsKey(issueId));
    } catch (error) {
      const message = (error as { error?: string } | undefined)?.error ?? "";
      setToast({ type: "error", title: t("atlante.approval.error"), message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className={cn("my-3 flex flex-col gap-2.5 rounded-lg border border-subtle px-4 py-3.5", TONES[tone])}
      data-atlante="approval-box"
      data-status={approval.status}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <Icon width={18} height={18} className="shrink-0" />
          <span className="text-body-sm-medium">{asking ? t("atlante.approval.asking_title") : content.title}</span>
        </div>
        {content.badge && !asking && (
          <span className="shrink-0 rounded-sm border border-subtle bg-surface-1 px-1.5 py-0.5 text-caption-sm-medium text-secondary">
            {approval.used > approval.included
              ? t("atlante.approval.badge_extra", { number: approval.used - approval.included })
              : approval.used === 0
                ? t("atlante.approval.badge_first", { included: approval.included })
                : t("atlante.approval.badge", { round: approval.used, included: approval.included })}
          </span>
        )}
      </div>
      {!asking && <p className="ml-7 text-body-xs-regular text-secondary">{content.text}</p>}
      {content.quote && !asking && (
        <div className="ml-7 rounded-sm border-l-2 border-subtle bg-surface-1 px-3 py-2 text-body-xs-regular text-secondary">
          “{content.quote}”
        </div>
      )}
      {content.action && !disabled && !asking && (
        <div className="ml-7 flex flex-wrap items-center justify-between gap-2">
          <span className="text-caption-sm-regular text-tertiary">{t("atlante.approval.hint")}</span>
          <div className="flex gap-2">
            {/* Also while the silent consent waits to be confirmed: the client may have answered after the 15 days
                (Rick, 10 November). After the confirmation the box has no buttons any more. */}
            {(content.action === "answer" || content.action === "confirm") && (
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                onClick={() => {
                  setNote("");
                  setCounts(true);
                  setRows([]);
                  setAsking(true);
                }}
                label={t("atlante.approval.ask_changes")}
              />
            )}
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              loading={busy}
              onClick={() =>
                void answer(
                  content.action === "send"
                    ? "inviata"
                    : content.action === "confirm"
                      ? "silenzio_assenso"
                      : "approvata"
                )
              }
              label={t(
                content.action === "send"
                  ? "atlante.approval.sent"
                  : content.action === "confirm"
                    ? "atlante.approval.confirm"
                    : "atlante.approval.approve"
              )}
            />
          </div>
        </div>
      )}
      {asking && (
        <div className="ml-7 flex flex-col gap-2">
          <label className="flex flex-col gap-1 text-caption-sm-medium text-secondary">
            {t("atlante.approval.note_label")}
            <textarea
              className="min-h-16 rounded-md border border-subtle bg-surface-1 px-2 py-1.5 text-body-xs-regular text-primary outline-none focus:border-accent-strong"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              data-atlante="approval-note"
            />
          </label>
          <AskedCorrections
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            issueId={issueId}
            kind={approval.reference}
            rows={rows}
            onChange={setRows}
          />
          <RoundChoice approval={approval} counts={counts} onChange={setCounts} />
          {approval.to_confirm && (
            <p className="text-caption-sm-regular text-secondary" data-atlante="approval-after-the-days">
              {t("atlante.approval.asking_late")}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              onClick={() => setAsking(false)}
              label={t("atlante.approval.cancel")}
            />
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              loading={busy}
              onClick={() => void answer("modifiche")}
              label={t("atlante.approval.send_changes")}
            />
          </div>
        </div>
      )}
    </div>
  );
}

/** "Che tipo di modifica è?": two clear choices in place of the old box (screen 10). Who records the client's
 * answer proposes; who makes the change can still change it with "Cambia" in the Revisioni section. */
function RoundChoice({
  approval,
  counts,
  onChange,
}: {
  approval: TAtlanteApproval;
  counts: boolean;
  onChange: (counts: boolean) => void;
}) {
  const { t } = useTranslation();
  const file = approval.round + 1;
  // A round is a request for changes: this one would be the next after the ones already asked.
  const next = approval.used + 1;
  const extra = next > approval.included;
  const choices = [
    {
      value: true,
      title: t("atlante.approval.kind_round"),
      lines: [
        t("atlante.approval.kind_round_text", { file }),
        extra
          ? t("atlante.approval.kind_round_extra", { number: next - approval.included, included: approval.included })
          : t("atlante.approval.kind_round_counts", { round: next, included: approval.included }),
      ],
    },
    {
      value: false,
      title: t("atlante.approval.kind_micro"),
      lines: [
        t("atlante.approval.kind_micro_text", { round: approval.round }),
        t("atlante.approval.kind_micro_counts"),
      ],
    },
  ];
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-caption-sm-medium text-secondary">{t("atlante.approval.kind_title")}</span>
      <div
        className="grid grid-cols-1 gap-2 sm:grid-cols-2"
        role="radiogroup"
        aria-label={t("atlante.approval.kind_title")}
      >
        {choices.map((choice) => {
          const chosen = counts === choice.value;
          return (
            <button
              key={String(choice.value)}
              type="button"
              role="radio"
              aria-checked={chosen}
              onClick={() => onChange(choice.value)}
              className={cn(
                "flex items-start gap-2.5 rounded-md border px-3 py-2.5 text-left",
                chosen ? "border-accent-strong bg-surface-1" : "border-subtle bg-surface-1 hover:border-strong"
              )}
              data-atlante={choice.value ? "approval-kind-round" : "approval-kind-micro"}
            >
              <span
                className={cn(
                  "mt-0.5 flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full border",
                  chosen ? "border-accent-strong" : "border-strong"
                )}
              >
                {chosen && <span className="h-2 w-2 rounded-full bg-accent-primary" />}
              </span>
              <span className="flex flex-col gap-0.5">
                <span className="text-body-xs-medium text-primary">{choice.title}</span>
                {choice.lines.map((line) => (
                  <span
                    key={line}
                    className={cn(
                      "text-caption-sm-regular",
                      choice.value && extra && line === choice.lines[1] ? "text-danger-primary" : "text-secondary"
                    )}
                  >
                    {line}
                  </span>
                ))}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}

/** What the client asks, one row per thing to correct, with the reference of the kind of work: the rows of
 * the Revisioni section. Optional: they can be written there later too. */
function AskedCorrections({
  workspaceSlug,
  projectId,
  issueId,
  kind,
  rows,
  onChange,
}: {
  workspaceSlug: string;
  projectId: string;
  issueId: string;
  kind: TAtlanteApproval["reference"];
  rows: TAskedRow[];
  onChange: (rows: TAskedRow[]) => void;
}) {
  const { t } = useTranslation();
  const [text, setText] = useState("");
  const [reference, setReference] = useState("");
  const image = useMarkedImage(workspaceSlug, projectId, issueId);
  const typed = TYPED_REFERENCES.includes(kind);
  const add = () => {
    if (!text.trim()) return;
    onChange([
      ...rows,
      {
        key: crypto.randomUUID(),
        testo: text.trim(),
        riferimento: typed ? reference.trim() : undefined,
        allegato: image.attachment?.id,
        image: image.attachment?.name,
      },
    ]);
    setText("");
    setReference("");
    image.clear();
  };
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-caption-sm-medium text-secondary">{t("atlante.approval.corrections_label")}</span>
      <div className="flex flex-col gap-1 rounded-md border border-subtle bg-surface-1 px-2.5 py-2">
        {rows.map((row) => (
          <div key={row.key} className="flex items-start gap-2 py-1 text-body-xs-regular text-primary">
            {row.riferimento && (
              <code className="font-mono shrink-0 rounded-sm bg-layer-1 px-1.5 py-0.5 text-caption-sm-regular text-secondary">
                {referenceText(kind, row.riferimento)}
              </code>
            )}
            {row.image && (
              <span className="flex shrink-0 items-center gap-1 rounded-sm border border-subtle px-1.5 py-0.5 text-caption-sm-regular text-secondary">
                <AttachOutline width={12} height={12} />
                {row.image}
              </span>
            )}
            <span className="min-w-0 flex-1 break-words">{row.testo}</span>
            <button
              type="button"
              className="shrink-0 text-tertiary hover:text-primary"
              onClick={() => onChange(rows.filter((other) => other.key !== row.key))}
              aria-label={t("atlante.approval.corrections_remove")}
            >
              <CloseCircleOutline width={14} height={14} />
            </button>
          </div>
        ))}
        <div className="flex flex-wrap items-center gap-2">
          {typed && kind && (
            <input
              className="font-mono w-20 rounded-md border border-subtle bg-surface-1 px-2 py-1 text-caption-sm-regular text-primary outline-none focus:border-accent-strong"
              value={reference}
              onChange={(event) => setReference(event.target.value)}
              placeholder={
                kind === "minuto"
                  ? "0:00"
                  : t(`atlante.reviews.ref_${kind === "pagina" ? "page" : kind === "elemento" ? "element" : "slide"}`)
              }
              aria-label={t("atlante.reviews.reference_label")}
              maxLength={60}
            />
          )}
          <input
            className="min-w-32 flex-1 rounded-md border border-subtle bg-surface-1 px-2 py-1 text-body-xs-regular text-primary outline-none focus:border-accent-strong"
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                add();
              }
            }}
            placeholder={t("atlante.reviews.add_placeholder")}
            aria-label={t("atlante.reviews.add_label")}
            maxLength={1000}
            data-atlante="approval-correction"
          />
          <MarkedImagePicker image={image} />
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            disabled={!text.trim() || image.uploading}
            onClick={add}
            label={t("atlante.reviews.add")}
          />
        </div>
      </div>
    </div>
  );
}
