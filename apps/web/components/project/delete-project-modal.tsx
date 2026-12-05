/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useParams } from "next/navigation";
import { Controller, useForm } from "react-hook-form";
import { WarningTriangleOutline } from "@makeplane/propel/icons";
// Plane imports
import { Field } from "@makeplane/propel/components/field";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { Button } from "@makeplane/propel/components/button";
import { setToast } from "@plane/blocks/toast";
import type { IProject } from "@plane/types";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
// hooks
import { useProject } from "@/hooks/store/use-project";
import { useAppRouter } from "@/hooks/use-app-router";

type DeleteProjectModal = {
  isOpen: boolean;
  project: IProject;
  onClose: () => void;
};

const defaultValues = {
  projectName: "",
  confirmDelete: "",
};

export function DeleteProjectModal(props: DeleteProjectModal) {
  const { isOpen, project, onClose } = props;
  // store hooks
  const { deleteProject } = useProject();
  // router
  const router = useAppRouter();
  const { workspaceSlug, projectId } = useParams();
  // form info
  const {
    control,
    formState: { errors, isSubmitting },
    handleSubmit,
    reset,
    watch,
  } = useForm({ defaultValues });

  const canDelete = watch("projectName") === project?.name && watch("confirmDelete") === "elimina il progetto"; // ATLANTE: in Italian

  const handleClose = () => {
    const timer = setTimeout(() => {
      reset(defaultValues);
      clearTimeout(timer);
    }, 350);

    onClose();
  };

  const onSubmit = async () => {
    if (!workspaceSlug || !canDelete) return;

    try {
      await deleteProject(workspaceSlug.toString(), project.id);
      if (projectId && projectId.toString() === project.id) router.push(`/${workspaceSlug}/projects`);
      handleClose();
      setToast({
        type: "success",
        title: "Eliminato", // ATLANTE: in Italian
        message: "Il progetto è stato eliminato.",
      });
    } catch (_error) {
      setToast({
        type: "error",
        title: "Errore", // ATLANTE: in Italian
        message: "Qualcosa non è andato. Riprova tra poco.",
      });
    }
  };

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open) handleClose();
      }}
    >
      <DialogContent size="md">
        <form onSubmit={handleSubmit(onSubmit)} className="flex min-h-0 flex-1 flex-col">
          <DialogMain>
            <DialogHeader>
              <div className="flex w-full items-center justify-start gap-6">
                <span className="place-items-center rounded-full bg-danger-subtle p-4">
                  <WarningTriangleOutline className="h-6 w-6 text-danger-primary" aria-hidden="true" />
                </span>
                <DialogHeading>
                  <DialogTitle>Elimina il progetto</DialogTitle> {/* ATLANTE: in Italian */}
                </DialogHeading>
              </div>
            </DialogHeader>
            <DialogBody>
              <div className="flex flex-col gap-6">
                <p className="text-13 leading-7 text-secondary">
                  {/* ATLANTE: in Italian */}
                  Vuoi davvero eliminare il progetto <span className="font-semibold break-words">{project?.name}</span>?
                  Tutti i suoi dati verranno tolti per sempre: non si può tornare indietro.
                </p>
                <div className="text-secondary">
                  <p className="text-13 break-words">
                    {/* ATLANTE: in Italian */}
                    Scrivi il nome del progetto <span className="font-medium text-primary">{project?.name}</span> per
                    continuare:
                  </p>
                  <Controller
                    control={control}
                    name="projectName"
                    render={({ field: { value, onChange, ref } }) => (
                      <Field name="projectName" invalid={Boolean(errors.projectName)}>
                        <InputGroup size="2xl">
                          <Input
                            size="2xl"
                            id="projectName"
                            name="projectName"
                            type="text"
                            value={value}
                            onChange={onChange}
                            ref={ref}
                            placeholder="Nome del progetto" // ATLANTE: in Italian
                            autoComplete="off"
                          />
                        </InputGroup>
                      </Field>
                    )}
                  />
                </div>
                <div className="text-secondary">
                  <p className="text-13">
                    {/* ATLANTE: in Italian */}
                    Per confermare scrivi qui sotto{" "}
                    <span className="font-medium text-primary">elimina il progetto</span>:
                  </p>
                  <Controller
                    control={control}
                    name="confirmDelete"
                    render={({ field: { value, onChange, ref } }) => (
                      <Field name="confirmDelete" invalid={Boolean(errors.confirmDelete)}>
                        <InputGroup size="2xl">
                          <Input
                            size="2xl"
                            id="confirmDelete"
                            name="confirmDelete"
                            type="text"
                            value={value}
                            onChange={onChange}
                            ref={ref}
                            placeholder="Scrivi «elimina il progetto»" // ATLANTE: in Italian
                            autoComplete="off"
                          />
                        </InputGroup>
                      </Field>
                    )}
                  />
                </div>
              </div>
            </DialogBody>
          </DialogMain>
          <DialogActions>
            <Button variant="secondary" size="md" stretch="auto" label="Annulla" onClick={handleClose} />{" "}
            {/* ATLANTE: button in Italian */}
            <Button
              variant="danger"
              size="md"
              stretch="auto"
              type="submit"
              label={isSubmitting ? "Elimino…" : "Elimina il progetto"} // ATLANTE: in Italian
              disabled={!canDelete}
              loading={isSubmitting}
            />
          </DialogActions>
        </form>
      </DialogContent>
    </Dialog>
  );
}
