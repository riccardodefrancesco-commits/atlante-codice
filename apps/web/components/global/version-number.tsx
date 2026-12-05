/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// assets
import { useTranslation } from "@plane/i18n";
import { atlanteVersionLabel } from "@/atlante/version"; // ATLANTE: the version of Atlante, not the one of Plane

export function PlaneVersionNumber() {
  const { t } = useTranslation();
  return (
    <span>
      {t("atlante.about.version", { version: atlanteVersionLabel() })}
      {/* ATLANTE: as in "Informazioni su Atlante" */}
    </span>
  );
}
