/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { MouseEvent, ReactNode } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  BoardLayoutOutline,
  CopyOutline,
  LinkOutline,
  MoreHorizontalOutline,
  SettingsOutline,
  StarFilled,
  StarOutline,
  StartDateOutline,
} from "@makeplane/propel/icons";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import type { TProject } from "@plane/types";
import { cn, copyUrlToClipboard } from "@plane/utils";
import { ArchiveRestoreProjectModal } from "@/components/project/archive-restore-modal";
import { DeleteProjectModal } from "@/components/project/delete-project-modal";
import { JoinProjectModal } from "@/components/project/join-project-modal";
import { getCoverImageDisplayURL } from "@/helpers/cover-image.helper";
import { useProject } from "@/hooks/store/use-project";
import { useUserPermissions } from "@/hooks/store/user";
import { useAppRouter } from "@/hooks/use-app-router";
import { ClientCodeChip } from "@/atlante/components/client-badge";
import { duplicateWindows } from "@/atlante/duplicate";
import { AtlantePersonAvatar } from "@/atlante/components/person-avatar";
import { personName } from "@/atlante/person-name";
import type { TAtlanteProjectRow } from "@/atlante/projects-list";
import { useMember } from "@/hooks/store/use-member";
import { AtlanteClientSymbol, AtlanteProjectCover } from "./client-mark";

/** The faces of who works on the project: at most three, then "+N". 20 px as in the drawing, so the Account's name
 * stays whole on a card at 1440 px (riprova breve del pezzo 6: "Alessa…"). */
export const ProjectPeople = observer(function ProjectPeople({ ids }: { ids: string[] }) {
  if (!ids.length) return null;
  return (
    <span className="flex items-center" data-atlante="project-people">
      {ids.slice(0, 3).map((id) => (
        <span key={id} className="border-surface-1 -ml-1 rounded-full border-[1.5px] first:ml-0">
          <AtlantePersonAvatar id={id} size="xs" />
        </span>
      ))}
      {ids.length > 3 && <span className="ml-1 text-caption-sm-regular text-tertiary">+{ids.length - 3}</span>}
    </span>
  );
});

/** "9 di 14 fatte a ottobre": the bar and the sentence. */
/** The bar and the sentence of the progress; the same in the client sheet, tab Progetti (prova del pezzo 6). */
export function ProgressBar({
  row,
  short = false,
}: {
  row: Pick<TAtlanteProjectRow, "done" | "total" | "progress_text"> & { progress_short?: string };
  short?: boolean;
}) {
  const value = row.total ? Math.round((100 * (row.done ?? 0)) / row.total) : 0;
  return (
    <>
      <span
        className={cn("block h-1 overflow-hidden rounded-full bg-layer-3", short ? "w-[52px] shrink-0" : "w-full")}
        role="progressbar"
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <span className="block h-full rounded-full bg-success-primary" style={{ width: `${value}%` }} />
      </span>
      <span className="text-caption-md-regular whitespace-nowrap text-tertiary">
        {short ? row.progress_short : row.progress_text}
      </span>
    </>
  );
}

/** "14 aperte · 1 in ritardo": the late ones in red, only if there are some. */
export function OpenAndLate({ row }: { row: TAtlanteProjectRow }) {
  const { t } = useTranslation();
  return (
    <span className="flex items-center gap-1.5 text-body-xs-regular text-secondary">
      <span>{t("atlante.projects.open", { count: row.open ?? 0 })}</span>
      {(row.late ?? 0) > 0 && (
        <>
          <span className="text-placeholder">·</span>
          <span className="text-danger-primary">{t("atlante.projects.late", { count: row.late })}</span>
        </>
      )}
    </span>
  );
}

export function NextRelease({ row }: { row: TAtlanteProjectRow }) {
  const { t } = useTranslation();
  if (!row.release_text) return null;
  return (
    <span className="flex items-center gap-1.5 text-body-xs-regular text-secondary" data-atlante="project-release">
      <StartDateOutline width={13} height={13} className="shrink-0 text-tertiary" />
      {t("atlante.projects.next_release", { day: row.release_text })}
    </span>
  );
}

/** The kind of work with the icon of the template. */
export function ProjectKind({ kind }: { kind: string | null }) {
  if (!kind) return null;
  return (
    <span className="flex items-center gap-1 text-caption-md-regular text-secondary">
      <BoardLayoutOutline width={13} height={13} className="shrink-0 text-tertiary" />
      {kind}
    </span>
  );
}

/** What happens with a click on a project: the board if the person is in it; otherwise Plane's "Entra". */
export function useOpenProject(project: TProject, row: TAtlanteProjectRow) {
  const { workspaceSlug } = useParams();
  const router = useAppRouter();
  const [joining, setJoining] = useState(false);
  const open = () => {
    if (project.archived_at) return;
    if (row.member) router.push(`/${workspaceSlug}/projects/${project.id}/issues`);
    else setJoining(true);
  };
  const joinModal = workspaceSlug ? (
    <JoinProjectModal
      workspaceSlug={workspaceSlug.toString()}
      project={project}
      isOpen={joining}
      handleClose={() => setJoining(false)}
    />
  ) : null;
  return { open, joinModal };
}

/** A button on the card: its click does not open the project too. */
function stop(event: MouseEvent, then: () => void) {
  event.preventDefault();
  event.stopPropagation();
  then();
}

/** The star of the favorites and "Copia il link", as on Plane's card: they show passing over the card. With them
 * the three dots of the menu of the project, with "Duplica progetto" (pezzo 8) for who can create projects and is of
 * the team of this one, and its settings. */
export const ProjectQuickActions = observer(function ProjectQuickActions(props: {
  project: TProject;
  className?: string;
}) {
  const { project, className } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const router = useAppRouter();
  const { addProjectToFavorites, removeProjectFromFavorites } = useProject();
  const { allowPermissions } = useUserPermissions();
  const [menuOpen, setMenuOpen] = useState(false);
  const slug = workspaceSlug?.toString() ?? "";
  const team = [EUserPermissions.ADMIN, EUserPermissions.MEMBER];
  const inTeam = allowPermissions(team, EUserPermissionsLevel.PROJECT, slug, project.id);
  const canDuplicate = inTeam && allowPermissions(team, EUserPermissionsLevel.WORKSPACE, slug);
  const toggleFavorite = () => {
    const call = project.is_favorite ? removeProjectFromFavorites : addProjectToFavorites;
    call(slug, project.id).catch(() =>
      setToast({ type: "error", title: t("atlante.projects.error"), message: t("atlante.projects.favorite_error") })
    );
  };
  const copyLink = () =>
    copyUrlToClipboard(`${slug}/projects/${project.id}/issues`).then(() =>
      setToast({ type: "success", title: t("atlante.projects.link_copied") })
    );
  const button = (label: string, icon: ReactNode, action: () => void) => (
    <Tooltip label={label}>
      <button
        type="button"
        aria-label={label}
        className="grid size-7 place-items-center rounded-md bg-surface-1/90 text-secondary shadow-raised-100 hover:text-primary"
        onClick={(event) => stop(event, action)}
      >
        {icon}
      </button>
    </Tooltip>
  );
  return (
    <span
      className={cn("flex items-center gap-1", className, { "opacity-100!": menuOpen })}
      data-atlante="project-actions"
    >
      {/* On a phone only the three dots, always in sight: there is no passing over (pezzo 8). */}
      <span className="flex items-center gap-1 max-md:hidden">
        {button(
          project.is_favorite ? t("atlante.projects.unfavorite") : t("atlante.projects.favorite"),
          project.is_favorite ? (
            <StarFilled width={14} height={14} className="text-warning-primary" />
          ) : (
            <StarOutline width={14} height={14} />
          ),
          toggleFavorite
        )}
        {button(t("atlante.projects.copy_link"), <LinkOutline width={14} height={14} />, () => void copyLink())}
      </span>
      {inTeam && (
        <Menu onOpenChange={setMenuOpen}>
          <MenuTrigger
            render={
              <button
                type="button"
                aria-label={t("atlante.duplicate.project_more")}
                className="grid size-7 place-items-center rounded-md bg-surface-1/90 text-secondary shadow-raised-100 hover:text-primary"
                onClick={(event) => event.stopPropagation()}
                data-atlante="project-menu"
              >
                <MoreHorizontalOutline width={14} height={14} />
              </button>
            }
          />
          <MenuContent side="bottom" align="end">
            {canDuplicate && (
              <MenuItem
                icon={<Icon icon={CopyOutline} />}
                label={t("atlante.duplicate.project")}
                onClick={() => duplicateWindows.duplicateProject(project.id)}
              />
            )}
            <MenuItem
              icon={<Icon icon={SettingsOutline} />}
              label={t("atlante.duplicate.project_settings")}
              onClick={() => router.push(`/${slug}/settings/projects/${project.id}`)}
            />
          </MenuContent>
        </Menu>
      )}
    </span>
  );
});

/** Archived: "Ripristina" and "Elimina", only for the admin. */
export const ArchivedActions = observer(function ArchivedActions(props: { project: TProject; isAdmin: boolean }) {
  const { project, isAdmin } = props;
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const [restoring, setRestoring] = useState(false);
  const [deleting, setDeleting] = useState(false);
  if (!isAdmin || !workspaceSlug) return null;
  return (
    <span className="flex items-center gap-2" data-atlante="project-archived-actions">
      <Button
        variant="secondary"
        size="sm"
        stretch="auto"
        label={t("atlante.projects.restore")}
        onClick={(event) => {
          event.stopPropagation();
          setRestoring(true);
        }}
      />
      <Button
        variant="danger-outline"
        size="sm"
        stretch="auto"
        label={t("atlante.projects.delete")}
        onClick={(event) => {
          event.stopPropagation();
          setDeleting(true);
        }}
      />
      <ArchiveRestoreProjectModal
        workspaceSlug={workspaceSlug.toString()}
        projectId={project.id}
        isOpen={restoring}
        onClose={() => setRestoring(false)}
        archive={false}
      />
      <DeleteProjectModal project={project} isOpen={deleting} onClose={() => setDeleting(false)} />
    </span>
  );
});

type TCardProps = { project: TProject; row: TAtlanteProjectRow; isAdmin: boolean };

/** A card of the view Schede (regole_progetti.REGOLE): the image, the client and the kind, the name, the Account with
 * who works on it, the numbers and the progress. On the phone without the image. */
export const AtlanteProjectCard = observer(function AtlanteProjectCard(props: TCardProps) {
  const { project, row, isAdmin } = props;
  const { t } = useTranslation();
  const { getUserDetails } = useMember();
  const { open, joinModal } = useOpenProject(project, row);
  const archived = !!project.archived_at;
  const account = row.account ? getUserDetails(row.account) : undefined;
  const image = row.chosen_image ? getCoverImageDisplayURL(project.cover_image_url, null) : null;
  return (
    <>
      <div
        className={cn(
          "group relative flex flex-col overflow-hidden rounded-lg border border-subtle bg-surface-1 shadow-raised-100",
          archived ? "opacity-70" : "hover:border-strong"
        )}
        data-atlante="project-card"
        data-project={project.name}
      >
        {/* The whole card opens the project: a button under the content, which lets the clicks through. */}
        {!archived && (
          <button
            type="button"
            aria-label={project.name}
            onClick={open}
            className="absolute inset-0 z-0 cursor-pointer rounded-lg focus-visible:outline-2 focus-visible:outline-accent-strong"
            data-atlante="project-card-open"
          />
        )}
        <span className="pointer-events-none relative flex flex-1 flex-col">
          <AtlanteProjectCover
            client={row.client}
            image={image}
            fallbackCode={project.identifier}
            className="hidden md:flex"
          />
          {!archived && (
            <ProjectQuickActions
              project={project}
              className="pointer-events-auto absolute top-2 right-2 z-[1] opacity-0 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100 max-md:opacity-100"
            />
          )}
          <div className="flex flex-1 flex-col gap-2 px-3.5 pt-3 pb-3.5">
            <span className="flex min-w-0 items-center gap-2">
              <AtlanteClientSymbol client={row.client} size={20} className="md:hidden" />
              {row.client && <ClientCodeChip client={row.client} />}
              <ProjectKind kind={row.kind} />
              {archived && (
                <span className="ml-auto text-caption-sm-medium text-tertiary">{t("atlante.projects.archived")}</span>
              )}
            </span>
            <span className="truncate text-[15px] leading-5 font-semibold text-primary" title={project.name}>
              {project.name}
            </span>
            {(account || row.people.length > 0) && (
              <span className="flex items-center gap-1.5 text-body-xs-regular text-secondary max-md:hidden">
                {account && (
                  <>
                    <AtlantePersonAvatar id={row.account} size="xs" />
                    <span className="truncate">{account.first_name || personName(account)}</span>
                    <span className="text-tertiary">{t("atlante.projects.account")}</span>
                  </>
                )}
                <span className="ml-auto">
                  <ProjectPeople ids={row.people} />
                </span>
              </span>
            )}
            {/* A guest who sees only their own tasks gets no numbers of the others. */}
            {!row.limited && (
              <>
                <OpenAndLate row={row} />
                <NextRelease row={row} />
                <span className="mt-auto flex flex-col gap-1.5 pt-0.5">
                  <ProgressBar row={row} />
                </span>
              </>
            )}
            {archived && (
              <span className="pointer-events-auto">
                <ArchivedActions project={project} isAdmin={isAdmin} />
              </span>
            )}
          </div>
        </span>
      </div>
      {joinModal}
    </>
  );
});
