/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

/** Duplicare task e progetti (compito 03, pezzo 8; docs/proposta-chiudere-e-duplicare.md, approved by Rick on 29
 * October 2026).
 *
 * A task: one click in the menu of the card or of the sheet, no window. The copy is made by the server (first phase
 * of the template, people of the roles, no dates); here it enters the board on top of its column with the halo,
 * and Plane's notice says "Copia creata: ALFV-25" with Apri and Annulla, 5 seconds.
 * A project: a small window (components/duplicate/project-dialog.tsx).
 *
 * The channels of the task arrive with the 0.6: the server copies them unticked (duplicate.copy_channels), nothing
 * changes here (docs/proposta-canali.md, control 15). */

import { action, makeObservable, observable } from "mobx";
import { toastManager } from "@plane/blocks/toast";
import type { TIssue } from "@plane/types";

/** Plane's notice of the copy stays 5 seconds, as the one of a closing. */
export const DUPLICATE_NOTICE = 5000;

type TTranslate = (key: string, params?: Record<string, unknown>) => string;

/** What the server answers to "Duplica". */
export type TAtlanteCopy = {
  id: string;
  project_id: string;
  state_id: string;
  code: string;
  name: string;
  /** The first phase of the template: "Script". */
  phase: string;
  /** The name of the project, when the copy is born in another one. */
  project_name: string | null;
  sub_tasks: string[];
};

export type TAtlanteCopyTarget = { id: string; name: string; identifier: string; client_id: string | null };
export type TAtlanteCopyTargets = { kind: string | null; projects: TAtlanteCopyTarget[] };

export type TAtlanteProjectCopyForm = {
  source: { id: string; name: string };
  template: string | null;
  name: string;
  client_id: string | null;
  code: string;
  has_account: boolean;
  roles: { role: string; name: string; people: string[] }[];
  sections: number;
  labels: number;
  open_tasks: number;
};

/** The choices of the window, with the names the server reads. */
export type TAtlanteProjectCopyChoices = {
  nome: string;
  cliente: string | null;
  codice: string;
  ruoli: boolean;
  sezioni: boolean;
  etichette: boolean;
  task: boolean;
  account?: string | null;
};

export type TAtlanteProjectCopied = { id: string; name: string; identifier: string; tasks: number };
export type TAtlanteProjectCopyErrors = Partial<Record<"nome" | "cliente" | "codice" | "account" | "task", string>>;

/** The two lines of the notice: "Copia creata: ALFV-25" (in another project: "Copia creata in Delta Vini · Video:
 * DLTV-17") and, under it, where it restarts from. */
export function copyNoticeTexts(copy: TAtlanteCopy, t: TTranslate) {
  return {
    title: copy.project_name
      ? t("atlante.duplicate.created_in", { project: copy.project_name, code: copy.code })
      : t("atlante.duplicate.created", { code: copy.code }),
    description: t("atlante.duplicate.restarts", { phase: copy.phase }),
  };
}

/** Plane's notice of a copy, 5 seconds, with Apri and Annulla. */
export function showCopyNotice({
  copy,
  onOpen,
  onUndo,
  t,
}: {
  copy: TAtlanteCopy;
  onOpen: () => void;
  onUndo: () => void;
  t: TTranslate;
}) {
  const { title, description } = copyNoticeTexts(copy, t);
  const id = toastManager.add({
    title,
    description,
    timeout: DUPLICATE_NOTICE,
    data: {
      variant: "success",
      actions: [
        {
          label: t("atlante.duplicate.open"),
          onClick: () => {
            toastManager.close(id);
            onOpen();
          },
        },
        {
          label: t("atlante.duplicate.undo"),
          onClick: () => {
            toastManager.close(id);
            onUndo();
          },
        },
      ],
    },
  });
  return id;
}

/** "Account Davide, social media manager Giulia, lead videomaker Daniele, editor Virginia e gli altri ruoli.": the
 * first four roles with their people, in the words of the window. The Account keeps its capital letter. */
export function rolesSummary(roles: TAtlanteProjectCopyForm["roles"], t: TTranslate, shown = 4): string {
  if (!roles.length) return t("atlante.duplicate.roles_none");
  const account = roles.filter((role) => role.role === "account");
  const others = roles.filter((role) => role.role !== "account");
  const ordered = [...account, ...others];
  const people = ordered
    .slice(0, shown)
    .map((role) => {
      const name = role.role === "account" ? role.name : role.name.toLowerCase();
      return `${name} ${role.people.join(" e ")}`;
    })
    .join(", ");
  const sentence = people.charAt(0).toUpperCase() + people.slice(1);
  return t(ordered.length > shown ? "atlante.duplicate.roles_more" : "atlante.duplicate.roles_all", {
    people: sentence,
  });
}

/** "Duplica progetto": the Account is asked when the people of the project are not copied, or when the project has
 * no Account to copy. A duplicated project without an Account would end among "Progetti senza Account". */
export const projectCopyNeedsAccount = (copiesPeople: boolean, hasAccount: boolean) => !copiesPeople || !hasAccount;

/** The button "Duplica progetto" is on only with a name, a code and, when it is asked, the Account (control 6 of
 * the proposal). */
export const projectCopyReady = (
  choices: { name: string; code: string; roles: boolean; account: string | null },
  hasAccount: boolean
) =>
  choices.name.trim().length > 0 &&
  choices.code.trim().length > 0 &&
  (!projectCopyNeedsAccount(choices.roles, hasAccount) || !!choices.account);

/** The errors of the window without the ones of the fields just changed: an error stays under its field only until
 * the person changes it. */
export const withoutErrors = (
  errors: TAtlanteProjectCopyErrors,
  fields: (keyof TAtlanteProjectCopyErrors)[]
): TAtlanteProjectCopyErrors => {
  if (!fields.some((field) => field in errors)) return errors;
  const left = { ...errors };
  for (const field of fields) delete left[field];
  return left;
};

/** The code as the server keeps it: capitals, letters and digits only, at most 12. */
export const cleanProjectCode = (value: string) =>
  value
    .toUpperCase()
    .replace(/[^A-Z0-9]/g, "")
    .slice(0, 12);

/** "Annulla la copia" is in the menu of a task only for who made it as a copy, while nobody has worked on it
 * (Rick, 15 November): the lists say who (`atlante_copy_by`), the server checks again when it is pressed. */
export const canUndoCopy = (madeBy: string | null | undefined, me: string | null | undefined) =>
  !!madeBy && madeBy === me;

/** After "Annulla la copia" (segnalazione C del 23 novembre): the sheet open on a task taken away closes, and on the
 * page of the task itself one goes back to the board of its project. `peekId` is the sheet open now, read when the
 * copy goes away and not when the menu was drawn; `pageItem` the "ALBV-95" of the address of the page of a task. */
export const afterUndo = (args: {
  removed: string[];
  peekId: string | null | undefined;
  pageItem: string | null | undefined;
  code: string | null | undefined;
  slug: string;
  projectId: string;
}): { closeSheet: boolean; goTo: string | null } => ({
  closeSheet: !!args.peekId && args.removed.includes(args.peekId),
  goTo:
    args.code && args.pageItem && args.pageItem.toUpperCase() === args.code.toUpperCase()
      ? `/${args.slug}/projects/${args.projectId}/issues/`
      : null,
});

/** The board is told that a phase got a card that was not dragged there (a copy): closed in the bar by hand, its
 * number goes up with the bounce; closed because empty, it opens (closed-phases.tsx listens). */
export const PHASE_RECEIVED = "atlante:phase-received";
export const tellPhaseReceived = (stateId: string) => {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent(PHASE_RECEIVED, { detail: { stateId } }));
};

/** The windows of Duplica, opened from menus that live inside Plane's lists: one place draws them
 * (components/duplicate/host.tsx). */
class DuplicateWindows {
  /** "Duplica in un altro progetto": the task, and what to do with the project chosen. */
  picker: { issue: TIssue; onPick: (projectId: string) => void } | null = null;
  /** "Duplica progetto": the project it starts from. */
  projectId: string | null = null;
  /** "Annulla la copia" of the menu of a copy: the question before it goes away, and what to do on yes. */
  undo: { code: string; name: string; onConfirm: () => Promise<void> } | null = null;

  constructor() {
    makeObservable(this, {
      picker: observable.ref,
      projectId: observable,
      undo: observable.ref,
      askUndo: action,
      pickProject: action,
      duplicateProject: action,
      close: action,
    });
  }

  pickProject(issue: TIssue, onPick: (projectId: string) => void) {
    this.picker = { issue, onPick };
  }

  duplicateProject(projectId: string) {
    this.projectId = projectId;
  }

  askUndo(code: string, name: string, onConfirm: () => Promise<void>) {
    this.undo = { code, name, onConfirm };
  }

  close() {
    this.picker = null;
    this.projectId = null;
    this.undo = null;
  }
}

export const duplicateWindows = new DuplicateWindows();
