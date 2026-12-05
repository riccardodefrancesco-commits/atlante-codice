/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";
import { ChevronDownOutline, ChevronRightOutline } from "@makeplane/propel/icons";
import { cn } from "@plane/utils";
import type { TSheetMode } from "@/atlante/task-sheet";
import type { TAtlanteSheetSectionKey } from "@/atlante/types";

type TIcon = React.FC<{ width?: number; height?: number; className?: string }>;

type Props = {
  sectionKey: TAtlanteSheetSectionKey;
  icon: TIcon;
  title: string;
  count?: number | null;
  /** One line on the right: how many things there are and what happened last. */
  summary?: ReactNode;
  /** After the summary, before the chevron: a badge or a small bar. */
  extra?: ReactNode;
  mode: TSheetMode;
  onToggle: () => void;
  children?: ReactNode;
};

/** The count next to the name of a section ("3 giri", "14"). */
export function AtlanteSheetCount({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex h-5 shrink-0 items-center rounded-full bg-accent-subtle-hover px-2 text-caption-md-medium whitespace-nowrap text-accent-primary">
      {children}
    </span>
  );
}

/** One section of the sheet (screen 9): icon, name, number and a line of summary, like the Revisioni section.
 * Closed, half open or open; a click on the header opens or closes it. */
export function AtlanteSheetSection(props: Props) {
  const { sectionKey, icon: Icon, title, count, summary, extra, mode, onToggle, children } = props;
  return (
    <section
      className="flex flex-col overflow-hidden rounded-[10px] border border-subtle bg-surface-1"
      data-atlante="sheet-section"
      data-section={sectionKey}
      data-mode={mode}
    >
      <button
        type="button"
        className="flex min-h-12 w-full items-center gap-2 px-4 py-3 text-left"
        onClick={onToggle}
        aria-expanded={mode !== "chiusa"}
        data-atlante="sheet-section-toggle"
      >
        <Icon width={16} height={16} className="shrink-0 text-secondary" />
        <span className="shrink-0 text-body-sm-semibold whitespace-nowrap text-primary">{title}</span>
        {count !== undefined && count !== null && <AtlanteSheetCount>{count}</AtlanteSheetCount>}
        <span className="ml-auto flex min-w-0 items-center gap-2.5">
          {summary && <span className="truncate text-caption-md-regular text-tertiary">{summary}</span>}
          {extra}
          {mode === "chiusa" ? (
            <ChevronRightOutline width={14} height={14} className="shrink-0 text-tertiary" />
          ) : (
            <ChevronDownOutline width={14} height={14} className="shrink-0 text-tertiary" />
          )}
        </span>
      </button>
      {mode !== "chiusa" && (
        <div className={cn("flex flex-col gap-2.5 px-4 pb-3.5")} data-atlante="sheet-section-body">
          {children}
        </div>
      )}
    </section>
  );
}
