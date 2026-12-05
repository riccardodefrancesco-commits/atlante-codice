/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect } from "react";

type PageHeadTitleProps = {
  title?: string;
  description?: string;
};

export function PageHead(props: PageHeadTitleProps) {
  const { title } = props;

  useEffect(() => {
    if (title) {
      // ATLANTE: the title before goes back when this one goes (closing Impostazioni, the page title returns)
      const before = document.title;
      document.title = title ?? "Plane | Simple, extensible, open-source project management tool.";
      return () => {
        document.title = before;
      };
    }
  }, [title]);

  return null;
}
