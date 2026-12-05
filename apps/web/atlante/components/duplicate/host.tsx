/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import { observer } from "mobx-react";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { useTranslation } from "@plane/i18n";
import { duplicateWindows } from "@/atlante/duplicate";
import { AtlanteOtherProjectDialog } from "./other-project-dialog";
import { AtlanteProjectDuplicateDialog } from "./project-dialog";

/** The one place that draws the windows of Duplica: the menus that open them live inside Plane's lists (the card,
 * the sheet, the sidebar), one for every row. */
export const AtlanteDuplicateHost = observer(function AtlanteDuplicateHost() {
  const { picker, projectId, undo } = duplicateWindows;
  const { t } = useTranslation();
  const [undoing, setUndoing] = useState(false);
  return (
    <>
      {undo && (
        <ConfirmDialog
          isOpen
          handleClose={() => duplicateWindows.close()}
          handleSubmit={async () => {
            setUndoing(true);
            await undo.onConfirm().finally(() => setUndoing(false));
            duplicateWindows.close();
          }}
          isSubmitting={undoing}
          variant="warning"
          title={t("atlante.duplicate.undo_copy_title", { code: undo.code })}
          content={t("atlante.duplicate.undo_copy_text", { name: undo.name })}
          primaryButtonText={{
            default: t("atlante.duplicate.undo_copy"),
            loading: t("atlante.duplicate.undo_copy_doing"),
          }}
          secondaryButtonText={t("atlante.duplicate.undo_copy_keep")}
        />
      )}
      {picker && (
        <AtlanteOtherProjectDialog
          issue={picker.issue}
          onPick={picker.onPick}
          onClose={() => duplicateWindows.close()}
        />
      )}
      {projectId && <AtlanteProjectDuplicateDialog projectId={projectId} onClose={() => duplicateWindows.close()} />}
    </>
  );
});
