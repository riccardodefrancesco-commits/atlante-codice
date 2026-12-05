/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The bar on top on the phone (zeta3-progetti#80, Rick's choice of 16 November 2026): the left menu opens and closes
 * with a button that is always there, and the search becomes a button, so the icons on the right stay in the screen.
 * Only below 768 px; above, Plane's bar is unchanged.
 */

import { observer } from "mobx-react";
import { LeftSidePaneOutline, SearchOutline } from "@makeplane/propel/icons";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Icon } from "@makeplane/propel/components/icon";
import { useTranslation } from "@plane/i18n";
import { useAppTheme } from "@/hooks/store/use-app-theme";
import { usePowerK } from "@/hooks/store/use-power-k";

export const AtlantePhoneMenuButton = observer(function AtlantePhoneMenuButton() {
  const { t } = useTranslation();
  const { sidebarCollapsed, toggleSidebar, sidebarPeek, toggleSidebarPeek } = useAppTheme();
  return (
    // Plane closes the open menu at a touch outside it: this button is the way to close it, not a touch outside.
    <div className="flex shrink-0 md:hidden" data-prevent-outside-click data-atlante="phone-menu">
      <IconButton
        size="md"
        variant="ghost"
        icon={<Icon icon={LeftSidePaneOutline} />}
        aria-label={t(sidebarCollapsed ? "atlante.phone.open_menu" : "atlante.phone.close_menu")}
        aria-expanded={!sidebarCollapsed}
        aria-controls="main-sidebar"
        onClick={() => {
          if (sidebarPeek) toggleSidebarPeek(false);
          toggleSidebar();
        }}
      />
    </div>
  );
});

export const AtlantePhoneSearchButton = observer(function AtlantePhoneSearchButton() {
  const { t } = useTranslation();
  const { togglePowerKModal } = usePowerK();
  return (
    <div className="flex shrink-0 md:hidden" data-atlante="phone-search">
      <IconButton
        size="md"
        variant="ghost"
        icon={<Icon icon={SearchOutline} />}
        aria-label={t("atlante.phone.search")}
        onClick={() => togglePowerKModal(true)}
      />
    </div>
  );
});

/** Below 768 px, with the menu open: a veil over the page; a touch on it closes the menu (Rick, 17 November). The bar
 * on top stays above it, so its button keeps opening and closing the menu. */
export const AtlantePhoneMenuBackdrop = observer(function AtlantePhoneMenuBackdrop() {
  const { t } = useTranslation();
  const { sidebarCollapsed, toggleSidebar } = useAppTheme();
  if (sidebarCollapsed !== false) return null;
  return (
    <button
      type="button"
      tabIndex={-1}
      aria-label={t("atlante.phone.close_menu")}
      data-atlante="phone-menu-backdrop"
      className="fixed inset-x-0 top-10 bottom-0 z-[19] cursor-default bg-backdrop md:hidden"
      onClick={() => toggleSidebar(true)}
    />
  );
});
