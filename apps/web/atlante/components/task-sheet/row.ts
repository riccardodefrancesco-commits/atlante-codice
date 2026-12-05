/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { ReactNode } from "react";

/** How a property of the task is laid out: a row of the old right column (Plane's
 * SidebarPropertyListItem), a box of the header of the sheet, or a row of Dettagli (screen 9). */
export type TAtlanteRowProps = {
  icon: React.FC<{ className?: string }>;
  label: string;
  children: ReactNode;
  appendElement?: ReactNode;
};

export type TAtlanteRow = (props: TAtlanteRowProps) => ReactNode;
