/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { PageHead } from "@/components/core/page-title";
import { AtlanteSferaPage } from "@/atlante/components/sfera/sfera-page";

export default function AtlanteSfera() {
  return (
    <>
      <PageHead title="Sfera di cristallo" />
      <AtlanteSferaPage />
    </>
  );
}
