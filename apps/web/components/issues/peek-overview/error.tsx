/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { ArrowNarrowRightOutline } from "@makeplane/propel/icons";
import { Tooltip } from "@makeplane/propel/components/tooltip";
// assets
import emptyIssue from "@/app/assets/empty-state/issue.svg?url";
// components
import { EmptyState } from "@/components/common/empty-state";
// hooks
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useTranslation } from "@plane/i18n"; // ATLANTE: in Italian

type TIssuePeekOverviewError = {
  removeRoutePeekId: () => void;
};

export function IssuePeekOverviewError(props: TIssuePeekOverviewError) {
  const { removeRoutePeekId } = props;
  // hooks
  const { isMobile } = usePlatformOS();
  const { t } = useTranslation(); // ATLANTE: task no longer there

  return (
    <div className="relative flex h-full w-full flex-col overflow-hidden">
      <div className="flex flex-shrink-0 justify-start">
        <Tooltip label={t("atlante.task_gone.close")} disabled={isMobile} /* ATLANTE: in Italian */>
          <button
            onClick={removeRoutePeekId}
            className="m-5 h-5 w-5"
            aria-label={t("atlante.task_gone.close")} /* ATLANTE: task no longer there */
          >
            <ArrowNarrowRightOutline className="h-4 w-4 text-tertiary hover:text-secondary" />
          </button>
        </Tooltip>
      </div>

      <div className="h-full w-full">
        <EmptyState
          image={emptyIssue ?? undefined}
          // ATLANTE: in Italian; a notice of a task deleted opens here (prova del pezzo 9, segnalazione 1)
          title={t("atlante.task_gone.title")}
          description={t("atlante.task_gone.description")}
        />
      </div>
    </div>
  );
}
