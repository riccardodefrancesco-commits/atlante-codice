/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Controller, useForm } from "react-hook-form";
import { PenTool } from "lucide-react";
import {
  CubeOutline,
  MonitorOutline,
  RefreshOutline,
  RocketOutline,
  TickOutline,
  ViewsOutline,
} from "@makeplane/propel/icons";
// plane imports
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import type { TUserProfile } from "@plane/types";
import { EOnboardingSteps } from "@plane/types";
// hooks
import { useUserProfile } from "@/hooks/store/user";
// local components
import { CommonOnboardingHeader } from "../common";
import type { TProfileSetupFormValues } from "../profile/root";

type Props = {
  handleStepChange: (step: EOnboardingSteps, skipInvites?: boolean) => void;
};

const ROLES = [
  // ATLANTE: in Italian
  { id: "product-manager", label: "Responsabile di prodotto", icon: CubeOutline },
  // ATLANTE: in Italian
  { id: "engineering-manager", label: "Responsabile tecnico", icon: ViewsOutline },
  // ATLANTE: in Italian
  { id: "designer", label: "Grafico", icon: PenTool },
  // ATLANTE: in Italian
  { id: "developer", label: "Sviluppatore", icon: MonitorOutline },
  // ATLANTE: in Italian
  { id: "founder-executive", label: "Titolare o dirigente", icon: RocketOutline },
  // ATLANTE: in Italian
  { id: "operations-manager", label: "Responsabile operativo", icon: RefreshOutline },
  // ATLANTE: in Italian
  { id: "others", label: "Altro", icon: CubeOutline },
];

const defaultValues = {
  role: "",
};

export const RoleSetupStep = observer(function RoleSetupStep({ handleStepChange }: Props) {
  // store hooks
  const { data: profile, updateUserProfile } = useUserProfile();
  // form info
  const {
    handleSubmit,
    control,
    formState: { errors, isSubmitting, isValid },
  } = useForm<TProfileSetupFormValues>({
    defaultValues: {
      ...defaultValues,
      role: profile?.role,
    },
    mode: "onChange",
  });

  // handle submit
  const handleSubmitUserPersonalization = async (formData: TProfileSetupFormValues) => {
    const profileUpdatePayload: Partial<TUserProfile> = {
      role: formData.role,
    };
    try {
      [await updateUserProfile(profileUpdatePayload)];
      setToast({
        type: "success",
        // ATLANTE: in Italian
        title: "Fatto",
        // ATLANTE: in Italian
        message: "Profilo configurato.",
      });
    } catch {
      setToast({
        type: "error",
        // ATLANTE: in Italian
        title: "Errore",
        // ATLANTE: in Italian
        message: "Non siamo riusciti a configurare il profilo. Riprova.",
      });
    }
  };

  const onSubmit = async (formData: TProfileSetupFormValues) => {
    if (!profile) return;
    await handleSubmitUserPersonalization(formData);
    handleStepChange(EOnboardingSteps.ROLE_SETUP);
  };

  const handleSkip = () => {
    handleStepChange(EOnboardingSteps.ROLE_SETUP);
  };

  const isButtonDisabled = !isSubmitting && isValid ? false : true;

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-10">
      {/* Header */}
      {/* ATLANTE: in Italian */}
      <CommonOnboardingHeader title="Qual è il tuo ruolo?" description="Prepariamo Atlante per come lavori." />
      {/* Role Selection */}
      <div className="flex flex-col gap-3">
        {/* ATLANTE: in Italian */}
        <p className="text-body-sm-semibold text-placeholder">Scegline uno</p>
        <Controller
          control={control}
          name="role"
          rules={{
            // ATLANTE: in Italian
            required: "Questo campo è obbligatorio",
          }}
          render={({ field: { value, onChange } }) => (
            <div className="flex flex-col gap-3">
              {ROLES.map((role) => {
                const Icon = role.icon;
                const isSelected = value === role.id;

                return (
                  <button
                    key={role.id}
                    onClick={(e) => {
                      e.stopPropagation();
                      e.preventDefault();
                      onChange(role.id);
                    }}
                    className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 transition-all duration-200 ${
                      isSelected
                        ? "border-accent-strong bg-accent-subtle text-accent-primary"
                        : "border-subtle text-tertiary hover:border-strong"
                    }`}
                  >
                    <div className="flex items-center space-x-3">
                      <Icon className="size-3.5" />
                      <span className="text-body-sm-semibold">{role.label}</span>
                    </div>
                    {isSelected && (
                      <>
                        <button
                          className={`border-blue-500 flex size-4 items-center justify-center rounded-sm border-2 bg-accent-primary`}
                        >
                          <TickOutline className="h-3 w-3 text-on-color" />
                        </button>
                      </>
                    )}
                  </button>
                );
              })}
            </div>
          )}
        />
        {errors.role && <span className="text-13 text-danger-primary">{errors.role.message}</span>}
      </div>
      {/* Action Buttons */}
      <div className="space-y-3">
        {/* ATLANTE: in Italian */}
        <Button variant="primary" type="submit" stretch="full" size="lg" disabled={isButtonDisabled} label="Continua" />
        <Button
          variant="ghost"
          onClick={handleSkip}
          stretch="full"
          size="lg"
          render={<button type="button" className="text-tertiary" />}
          // ATLANTE: in Italian
          label="Salta"
        />
      </div>
    </form>
  );
});
