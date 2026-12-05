/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { createContext, useContext } from "react";
import type { SelectContextValue } from "./types";

// Lets Select.Trigger / Select.Value read the current selection + renderers from the root.
export const SelectContext = createContext<SelectContextValue<unknown> | null>(null);

export function useSelectContext(): SelectContextValue<unknown> {
  const ctx = useContext(SelectContext);
  if (!ctx) throw new Error("Select.Trigger / Select.Value must be rendered inside <Select>.");
  return ctx;
}

// ATLANTE: the side the tooltips of the selects and the date pickers open on, for a whole area. The header of
// the task sheet puts them under the value, never over the name of its column (design system, 28 October).
export const SelectTooltipSideContext = createContext<"top" | "bottom">("top");
