/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { ArrowNarrowRightOutline, DueDateOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import type { TStateGroups } from "@plane/types";
import { cn } from "@plane/utils";
import type { TAtlanteSentencePiece, TAtlanteWorkRow } from "@/atlante/types";
import { ClientCodeChip } from "@/atlante/components/client-badge";

const SHORT_DATE = new Intl.DateTimeFormat("it-IT", { day: "numeric", month: "short" });

/** "28 ott". */
export function shortDate(day: string | null | undefined): string {
  if (!day) return "";
  const [year, month, date] = day.split("-").map(Number);
  return SHORT_DATE.format(new Date(year, month - 1, date)).replace(".", "");
}

/** The client's color: a square of 8 px in the rows, of 7 px in the week. */
export function ClientSquare({ color, size = 8 }: { color: string | null | undefined; size?: number }) {
  return (
    <span
      className="inline-block shrink-0 rounded-[3px]"
      style={{ width: size, height: size, backgroundColor: color ?? "var(--border-strong-1)" }}
      aria-hidden
    />
  );
}

/** The client's code in its color, the same piece as on the board cards. */
export function ClientCode(props: { client: { code: string; color: string } | null | undefined; size?: "sm" | "md" }) {
  const { client, size } = props;
  if (!client) return null;
  return <ClientCodeChip client={client} size={size} />;
}

/** A property of a row, as Plane's: the phase with its icon, the delivery with the calendar. */
export function PropertyChip({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex h-5 shrink-0 items-center gap-1 rounded-sm border border-subtle-1 px-1.5 text-caption-md-regular whitespace-nowrap text-secondary",
        className
      )}
    >
      {children}
    </span>
  );
}

export function PhaseChip({ phase }: { phase: TAtlanteWorkRow["phase"] }) {
  return (
    <PropertyChip>
      <StateGroupIcon stateGroup={phase.group as TStateGroups} color={phase.color} className="size-3" />
      {phase.name}
    </PropertyChip>
  );
}

export function DueChip({ due, late }: { due: string | null; late: boolean }) {
  if (!due) return null;
  return (
    <PropertyChip className={cn({ "text-danger-primary": late })}>
      <DueDateOutline width={12} height={12} />
      {shortDate(due)}
    </PropertyChip>
  );
}

/** A sentence of Atlante: the numbers in bold, the late part in red. */
export function Sentence({ pieces, className }: { pieces: TAtlanteSentencePiece[]; className?: string }) {
  // The pieces of a sentence never move: their place is their name.
  const named = pieces.map(([text, style], place) => ({ text, style, name: `${place}-${text}` }));
  return (
    <p className={className}>
      {named.map(({ text, style, name }) => (
        <span
          key={name}
          className={cn({
            "font-semibold text-primary": style === "b",
            "font-semibold text-danger-primary": style === "r",
          })}
        >
          {text}
        </span>
      ))}
    </p>
  );
}

/** The number in a pill, as in the sections of the sheet. */
export function CountPill({ value }: { value: number | string }) {
  return (
    <span className="inline-flex h-5 items-center rounded-full bg-accent-subtle-hover px-2 text-caption-md-medium text-accent-primary">
      {value}
    </span>
  );
}

/** A panel on the right (regole_home: "I pannelli a destra"): icon, title, number, what it holds, rows, a link. */
export function HomePanel(props: {
  icon: ReactNode;
  title: string;
  count?: number | null;
  subtitle: string;
  footer?: { label: string; onClick: () => void } | null;
  children: ReactNode;
  testId: string;
}) {
  const { icon, title, count, subtitle, footer, children, testId } = props;
  return (
    <section
      className="flex flex-col overflow-hidden rounded-[10px] border border-subtle bg-surface-1"
      data-atlante={testId}
    >
      <header className="flex items-start gap-2 border-b border-subtle px-3.5 py-3">
        <span className="mt-px flex size-4 shrink-0 items-center justify-center text-secondary">{icon}</span>
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="flex items-center gap-2 text-body-sm-semibold text-primary">
            {title}
            {count ? <CountPill value={count} /> : null}
          </span>
          <span className="text-caption-md-regular text-tertiary">{subtitle}</span>
        </span>
      </header>
      <div className="flex flex-col divide-y divide-subtle">{children}</div>
      {footer && (
        <button
          type="button"
          className="flex h-9 items-center gap-1.5 border-t border-subtle px-3.5 text-left text-caption-md-medium text-accent-primary hover:bg-layer-transparent-hover"
          onClick={footer.onClick}
        >
          {footer.label}
          <ArrowNarrowRightOutline width={14} height={14} />
        </button>
      )}
    </section>
  );
}
