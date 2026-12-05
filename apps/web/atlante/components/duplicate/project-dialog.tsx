/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { FormEvent } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Dialog, DialogContent } from "@makeplane/propel/components/dialog";
import { Field } from "@makeplane/propel/components/field";
import { Input, InputGroup } from "@makeplane/propel/components/input";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useProject } from "@/hooks/store/use-project";
import { useAppRouter } from "@/hooks/use-app-router";
import { AtlanteClientSelect } from "@/atlante/components/client-select";
import { AtlanteAccountPicker } from "@/atlante/components/phases/account-picker";
import {
  cleanProjectCode,
  projectCopyNeedsAccount,
  projectCopyReady,
  rolesSummary,
  withoutErrors,
} from "@/atlante/duplicate";
import { useAtlanteProjectCode } from "@/atlante/hooks/use-project-code";
import type { TAtlanteProjectCopyErrors, TAtlanteProjectCopyForm } from "@/atlante/duplicate";
import { atlanteDuplicateService } from "@/atlante/services/duplicate.service";

const FIELD_LABEL = "text-13 font-medium text-secondary";
const HELP = "pl-6 text-caption-sm-regular text-tertiary";
const ERROR = "text-11 text-danger-primary";

type TChoices = {
  name: string;
  clientId: string | null;
  code: string;
  roles: boolean;
  sections: boolean;
  labels: boolean;
  tasks: boolean;
  account: string | null;
};

/** "Duplica progetto" (compito 03, pezzo 8): a small window, because a new project needs at least its name, its
 * client and its code. The template stays the one of the project it comes from. Without "Ruoli e persone" the
 * Account is asked, as in the Nuovo progetto (decision of 28 October): without it the button stays off. */
export const AtlanteProjectDuplicateDialog = observer(function AtlanteProjectDuplicateDialog(props: {
  projectId: string;
  onClose: () => void;
}) {
  const { projectId, onClose } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const slug = workspaceSlug?.toString() ?? "";
  const { data: form, error } = useSWR<TAtlanteProjectCopyForm>(
    slug ? `ATLANTE_DUPLICATE_PROJECT_${slug}_${projectId}` : null,
    () => atlanteDuplicateService.projectForm(slug, projectId),
    { revalidateOnFocus: false, dedupingInterval: 0 }
  );

  return (
    <Dialog
      open
      disablePointerDismissal
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
    >
      <DialogContent size="md">
        {form ? (
          <ProjectDuplicateForm key={form.source.id} slug={slug} form={form} onClose={onClose} />
        ) : (
          <div className="flex flex-col gap-4 p-5" data-atlante="duplicate-project-loading">
            <h3 className="text-18 font-medium text-secondary">{t("atlante.duplicate.project")}</h3>
            <span className={error ? "text-body-xs-regular text-danger-primary" : "text-body-xs-regular text-tertiary"}>
              {error ? t("atlante.duplicate.form_error") : t("atlante.duplicate.form_loading")}
            </span>
            <div className="flex justify-end">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                onClick={onClose}
                label={t("atlante.duplicate.close")}
              />
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
});

const ProjectDuplicateForm = observer(function ProjectDuplicateForm(props: {
  slug: string;
  form: TAtlanteProjectCopyForm;
  onClose: () => void;
}) {
  const { slug, form, onClose } = props;
  const { t } = useTranslation();
  const router = useAppRouter();
  const { fetchProjects } = useProject();
  const [choices, setChoices] = useState<TChoices>({
    name: form.name,
    clientId: form.client_id,
    code: form.code,
    roles: true,
    sections: true,
    labels: true,
    tasks: false,
    account: null,
  });
  const [errors, setErrors] = useState<TAtlanteProjectCopyErrors>({});
  const [sending, setSending] = useState(false);
  const set = (change: Partial<TChoices>) => setChoices((before) => ({ ...before, ...change }));
  // An error of the server stays under its field only until the field changes (prova del 15 novembre, segnalazione
  // 1: "Questo codice è già di un altro progetto" stayed there after a free code was written).
  const clear = (...fields: (keyof TAtlanteProjectCopyErrors)[]) =>
    setErrors((before) => withoutErrors(before, fields));
  // The code follows the name while it is not written by hand, as in the Nuovo progetto (rule of 4 November: the
  // first four consonants, with a number when the code is taken).
  const [codeByHand, setCodeByHand] = useState(false);
  const proposeCode = useAtlanteProjectCode((code) => {
    set({ code });
    clear("codice");
  }, !codeByHand);

  // Without the people of the project, or when the project has no Account, the Account is chosen here.
  const needsAccount = projectCopyNeedsAccount(choices.roles, form.has_account);
  const ready = projectCopyReady(choices, form.has_account);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!ready || sending) return;
    setSending(true);
    setErrors({});
    try {
      const made = await atlanteDuplicateService.duplicateProject(slug, form.source.id, {
        nome: choices.name.trim(),
        cliente: choices.clientId,
        codice: choices.code.trim(),
        ruoli: choices.roles,
        sezioni: choices.sections,
        etichette: choices.labels,
        task: choices.tasks,
        ...(needsAccount ? { account: choices.account } : {}),
      });
      // The new project in Plane's menu (the list of projects reads again by itself), then its board.
      await fetchProjects(slug).catch(() => undefined);
      setToast({
        type: "success",
        title: t("atlante.duplicate.project_created"),
        message: made.tasks > 0 ? t("atlante.duplicate.project_created_tasks", { count: made.tasks }) : made.name,
      });
      onClose();
      router.push(`/${slug}/projects/${made.id}/issues`);
    } catch (problem) {
      const body = (problem ?? {}) as { errors?: TAtlanteProjectCopyErrors; error?: string };
      if (body.errors && Object.keys(body.errors).length > 0) setErrors(body.errors);
      else
        setToast({
          type: "error",
          title: t("atlante.duplicate.project_error"),
          message: body.error ?? t("atlante.duplicate.retry"),
        });
    } finally {
      setSending(false);
    }
  };

  return (
    <form onSubmit={(event) => void submit(event)} data-atlante="duplicate-project">
      <div className="space-y-4 p-5">
        <div className="flex flex-col gap-1">
          <h3 className="text-18 font-medium text-secondary">{t("atlante.duplicate.project")}</h3>
          <p className="text-body-xs-regular text-tertiary">
            {form.template
              ? t("atlante.duplicate.project_from", { name: form.source.name, template: form.template })
              : t("atlante.duplicate.project_from_plain", { name: form.source.name })}
          </p>
        </div>
        <div className="space-y-1">
          <label className={FIELD_LABEL} htmlFor="atlante-duplicate-name">
            {t("atlante.duplicate.name")}
          </label>
          <Field name="nome" invalid={Boolean(errors.nome)}>
            <InputGroup size="lg">
              <Input
                id="atlante-duplicate-name"
                size="lg"
                name="nome"
                value={choices.name}
                maxLength={255}
                onChange={(event) => {
                  set({ name: event.target.value });
                  clear("nome");
                  proposeCode(event.target.value);
                }}
              />
            </InputGroup>
          </Field>
          {errors.nome && (
            <span className={ERROR} role="alert">
              {errors.nome}
            </span>
          )}
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_180px]">
          <div className="flex flex-col gap-1">
            <span className={FIELD_LABEL}>{t("atlante.duplicate.client")}</span>
            <AtlanteClientSelect
              value={choices.clientId}
              onChange={(clientId) => {
                set({ clientId });
                clear("cliente");
              }}
              variant="pill-md"
              className="self-start"
            />
            {errors.cliente && (
              <span className={ERROR} role="alert">
                {errors.cliente}
              </span>
            )}
          </div>
          <div className="flex flex-col gap-1">
            <label className={FIELD_LABEL} htmlFor="atlante-duplicate-code">
              {t("atlante.duplicate.code")}
            </label>
            <Field name="codice" invalid={Boolean(errors.codice)}>
              <InputGroup size="lg">
                <Input
                  id="atlante-duplicate-code"
                  size="lg"
                  name="codice"
                  value={choices.code}
                  onChange={(event) => {
                    setCodeByHand(true);
                    set({ code: cleanProjectCode(event.target.value) });
                    clear("codice");
                  }}
                />
              </InputGroup>
            </Field>
            {errors.codice ? (
              <span className={ERROR} role="alert">
                {errors.codice}
              </span>
            ) : (
              <span className="text-11 text-tertiary">{t("atlante.duplicate.code_help")}</span>
            )}
          </div>
        </div>
        <div className="flex flex-col gap-2.5">
          <span className={FIELD_LABEL}>{t("atlante.duplicate.what")}</span>
          <span className="flex flex-col gap-0.5">
            <Checkbox
              label={t("atlante.duplicate.roles")}
              checked={choices.roles}
              onCheckedChange={(value) => set({ roles: value === true })}
            />
            <span className={HELP}>{rolesSummary(form.roles, t)}</span>
          </span>
          {needsAccount && (
            <div className="flex flex-col gap-1 pl-6" data-atlante="duplicate-account">
              <span className={FIELD_LABEL}>{t("atlante.duplicate.account")}</span>
              <AtlanteAccountPicker
                value={choices.account}
                onChange={(account) => {
                  set({ account });
                  clear("account");
                }}
                missing={Boolean(errors.account)}
              />
              <span className="text-caption-sm-regular text-tertiary">
                {choices.roles ? t("atlante.duplicate.account_help_missing") : t("atlante.duplicate.account_help")}
              </span>
              {errors.account && choices.account && (
                <span className={ERROR} role="alert">
                  {errors.account}
                </span>
              )}
            </div>
          )}
          <span className="flex flex-col gap-0.5">
            <Checkbox
              label={t("atlante.duplicate.sections")}
              checked={choices.sections}
              onCheckedChange={(value) => set({ sections: value === true })}
            />
            <span className={HELP}>{t("atlante.duplicate.sections_help", { count: form.sections })}</span>
          </span>
          <Checkbox
            label={t("atlante.duplicate.labels")}
            checked={choices.labels}
            onCheckedChange={(value) => set({ labels: value === true })}
          />
          <span className="flex flex-col gap-0.5">
            <Checkbox
              label={t("atlante.duplicate.tasks")}
              checked={choices.tasks}
              onCheckedChange={(value) => {
                set({ tasks: value === true });
                clear("task");
              }}
            />
            <span className={HELP}>{t("atlante.duplicate.tasks_help", { count: form.open_tasks })}</span>
            {errors.task && (
              <span className={`pl-6 ${ERROR}`} role="alert">
                {errors.task}
              </span>
            )}
          </span>
        </div>
        <p className="text-caption-md-regular text-tertiary">{t("atlante.duplicate.never")}</p>
      </div>
      <div className="flex items-center justify-end gap-2 border-t-[0.5px] border-subtle px-5 py-4">
        <Button variant="secondary" size="md" stretch="auto" onClick={onClose} label={t("atlante.duplicate.cancel")} />
        <Button
          variant="primary"
          size="md"
          stretch="auto"
          type="submit"
          disabled={!ready}
          loading={sending}
          label={t(sending ? "atlante.duplicate.submitting" : "atlante.duplicate.submit")}
          data-atlante="duplicate-project-submit"
        />
      </div>
    </form>
  );
});
