/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import useSWR from "swr";
import { Select, SelectDropdownPlacementContext } from "@plane/blocks/select";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsControlItem } from "@/components/settings/control-item";
import { atlantePhasesService } from "@/atlante/hooks/use-phases";
import type { TAtlanteFaustChoice } from "@/atlante/types";

const CHOICES: TAtlanteFaustChoice[] = ["sempre", "speciali", "mai"];
const PREFERENCES_KEY = "ATLANTE_PREFERENCES";
// The dropdown opens flush with the control's right edge, as the other rows of the page.
const DROPDOWN_PLACEMENT = { side: "bottom", align: "end" } as const;

/** "Festeggia con Faust" in the preferences of the profile (compito 03, pezzo 7): Sempre, Nei momenti speciali (at
 * the start), Mai. It follows the person on every device. The new Profile of the 0.8 shows it in its own page. */
export function AtlanteFaustPreference() {
  const { t } = useTranslation();
  const { data, mutate } = useSWR(PREFERENCES_KEY, () => atlantePhasesService.getPreferences(), {
    revalidateOnFocus: false,
  });
  const chosen = data?.faust ?? "speciali";

  const change = async (faust: TAtlanteFaustChoice) => {
    try {
      await mutate(atlantePhasesService.setPreferences({ faust }), {
        optimisticData: { faust },
        rollbackOnError: true,
        revalidate: false,
      });
      setToast({
        type: "success",
        title: t("atlante.preferences.saved"),
        message: t("atlante.preferences.faust_saved"),
      });
    } catch {
      setToast({ type: "error", title: t("atlante.preferences.not_saved"), message: t("atlante.preferences.retry") });
    }
  };

  return (
    <SettingsControlItem
      title={t("atlante.preferences.faust_title")}
      description={t(`atlante.preferences.faust_hint.${chosen}`)}
      control={
        <SelectDropdownPlacementContext.Provider value={DROPDOWN_PLACEMENT}>
          <Select<TAtlanteFaustChoice>
            getValues={() => CHOICES}
            value={chosen}
            onChange={(value) => void change(value as TAtlanteFaustChoice)}
            getOptionValue={(choice) => choice}
            getOptionLabel={(choice) => t(`atlante.preferences.faust_choice.${choice}`)}
            showSearch={false}
            pinSelected={false}
            contentSizing="anchor"
          >
            <Select.Trigger<TAtlanteFaustChoice>
              variant="select-md"
              className="w-48 max-w-full border-subtle-1"
              data-atlante="faust-preference"
            >
              <span className="min-w-0 grow truncate text-left">{t(`atlante.preferences.faust_choice.${chosen}`)}</span>
            </Select.Trigger>
          </Select>
        </SelectDropdownPlacementContext.Provider>
      }
    />
  );
}
