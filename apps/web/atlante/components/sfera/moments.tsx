/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { DueDateOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { cn } from "@plane/utils";
import type { TAtlanteMoment } from "@/atlante/types";

/** The five moments, the columns of the Sfera and of the Board of Il tuo lavoro (regole_sfera.py); Fatto is the
 * closed column on the right. */
export const OPEN_MOMENTS: TAtlanteMoment[] = [
  "da_iniziare",
  "in_lavorazione",
  "revisione_interna",
  "dal_cliente",
  "da_pubblicare",
];

/** The icon of a moment, as in the design: the circle of Plane's groups, half full for the review, the calendar for
 * what is to publish. */
export function MomentIcon({ moment, className }: { moment: TAtlanteMoment; className?: string }) {
  const size = cn("size-4 shrink-0", className);
  switch (moment) {
    case "da_iniziare":
      return <StateGroupIcon stateGroup="unstarted" color="#8B8D98" className={size} />;
    case "in_lavorazione":
      return <StateGroupIcon stateGroup="started" color="#F59E0B" className={size} />;
    case "revisione_interna":
      return (
        <svg viewBox="0 0 16 16" className={size} aria-hidden>
          <circle cx="8" cy="8" r="6.25" fill="none" stroke="#F59E0B" strokeWidth="1.5" />
          <path d="M8 1.75a6.25 6.25 0 0 1 0 12.5z" fill="#F59E0B" />
        </svg>
      );
    case "dal_cliente":
      return <StateGroupIcon stateGroup="backlog" color="#3E63DD" className={size} />;
    case "da_pubblicare":
      return <DueDateOutline className={cn(size, "text-[#12A594]")} />;
    case "fatto":
      return <StateGroupIcon stateGroup="completed" color="#46A758" className={size} />;
  }
}
