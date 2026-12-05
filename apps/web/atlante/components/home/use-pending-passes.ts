/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { setToast } from "@plane/blocks/toast";
import { API_BASE_URL } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { IssueService } from "@/services/issue/issue.service";
import { showClosingNotice } from "@/atlante/closing";
import { atlantePhasesService } from "@/atlante/hooks/use-phases";
import type { TAtlanteWorkRow } from "@/atlante/types";
import { adKey } from "@/atlante/text";

const issueService = new IssueService();

// The notice with Annulla stays this long: the task is passed on when it goes. Annulla puts it back exactly where
// it was, because nothing has moved yet (no phase rule to undo, no delivery date counted again).
export const PASS_WAIT = 5000;
// After "ho finito" closes a task: the time a second click of a double click does nothing.
export const DOUBLE_CLICK_GUARD = 600;

export type TPendingPass = { row: TAtlanteWorkRow; next: string; at: string };

const passUrl = (workspaceSlug: string, row: TAtlanteWorkRow) =>
  `${API_BASE_URL}/api/atlante/workspaces/${workspaceSlug}/projects/${row.project_id}/issues/${row.id}/scheda/`;

/** The circle "ho finito" of the Home (regole_home): it does what "Passa a <fase>" does in the sheet. */
export function usePendingPasses(workspaceSlug: string, onDone: () => void) {
  const { t } = useTranslation();
  const [pending, setPending] = useState<Record<string, TPendingPass>>({});
  const timers = useRef(new Map<string, ReturnType<typeof setTimeout>>());
  const waiting = useRef(new Map<string, TAtlanteWorkRow>());

  const forget = useCallback((id: string) => {
    clearTimeout(timers.current.get(id));
    timers.current.delete(id);
    waiting.current.delete(id);
  }, []);

  const commit = useCallback(
    async (row: TAtlanteWorkRow) => {
      forget(row.id);
      try {
        await atlantePhasesService.sheetAction(workspaceSlug, row.project_id, row.id, { azione: "passa" });
      } catch (error) {
        const message = (error as { error?: string } | undefined)?.error ?? "";
        setToast({ type: "error", title: t("atlante.sheet.pass_error"), message });
      } finally {
        setPending((before) => {
          const after = { ...before };
          delete after[row.id];
          return after;
        });
        onDone();
      }
    },
    [workspaceSlug, forget, onDone, t]
  );

  // Plane's translation function is a new one at every drawing of the page, and so is `commit`: the effect below
  // reads the latest through this, so it runs only when the person really leaves the Home (zeta3-progetti, prova
  // di Rick del pezzo 2: Annulla non funzionava perché ogni nuovo disegno faceva partire i passaggi in attesa).
  const latestCommit = useRef(commit);
  useEffect(() => {
    latestCommit.current = commit;
  }, [commit]);

  const cancel = useCallback(
    (id: string) => {
      forget(id);
      setPending((before) => {
        const after = { ...before };
        delete after[id];
        return after;
      });
    },
    [forget]
  );

  /** "ho finito" at the last phase closes the task (pezzo 7): at once, so Faust runs when the closing is saved;
   * the notice of the closing has its Annulla, which takes the task back to its phase. */
  const closing = useRef(new Set<string>());
  // The closed row leaves the list at once and the one below slides under the pointer: a double click must not close
  // it too (prova del pezzo 7). For half a second after a closing, "ho finito" does nothing.
  const quietUntil = useRef(0);
  const close = async (row: TAtlanteWorkRow) => {
    // Sent at once: nothing waits, so leaving the page has nothing to send.
    if (closing.current.has(row.id)) return;
    closing.current.add(row.id);
    quietUntil.current = Date.now() + DOUBLE_CLICK_GUARD;
    setPending((before) => ({
      ...before,
      [row.id]: { row, next: row.pass?.name ?? "", at: new Date().toISOString() },
    }));
    try {
      const sheet = await atlantePhasesService.sheetAction(workspaceSlug, row.project_id, row.id, { azione: "passa" });
      showClosingNotice({
        closing: sheet.closing ?? null,
        code: row.code,
        name: row.title,
        t,
        onUndo: () =>
          void issueService
            .patchIssue(workspaceSlug, row.project_id, row.id, { state_id: row.phase.state_id })
            .then(onDone, () => undefined),
      });
    } catch (error) {
      const message = (error as { error?: string } | undefined)?.error ?? "";
      setToast({ type: "error", title: t("atlante.sheet.pass_error"), message });
    } finally {
      closing.current.delete(row.id);
      // The row leaves the list now: half a second more for the second click of a double click.
      quietUntil.current = Date.now() + DOUBLE_CLICK_GUARD;
      setPending((before) => {
        const after = { ...before };
        delete after[row.id];
        return after;
      });
      onDone();
    }
  };

  const start = (row: TAtlanteWorkRow) => {
    if (!row.pass?.enabled || waiting.current.has(row.id) || Date.now() < quietUntil.current) return;
    if (row.pass.closes) return void close(row);
    const next = row.pass.name;
    setPending((before) => ({ ...before, [row.id]: { row, next, at: new Date().toISOString() } }));
    waiting.current.set(row.id, row);
    timers.current.set(
      row.id,
      setTimeout(() => void commit(row), PASS_WAIT)
    );
    setToast({
      type: "success",
      title: t(adKey("atlante.sheet.passed", next), { phase: next }),
      actionItems: [{ label: t("atlante.closed_phases.undo"), onClick: () => cancel(row.id) }],
    });
  };

  // Leaving the Home: the passes still waiting go now, the time for Annulla is over. Closing the page too: the
  // browser keeps the request alive after the page is gone.
  useEffect(() => {
    const stillWaiting = waiting.current;
    const stillTimed = timers.current;
    const leaving = () => {
      for (const row of stillWaiting.values()) {
        void fetch(passUrl(workspaceSlug, row), {
          method: "POST",
          keepalive: true,
          credentials: "include",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ azione: "passa" }),
        });
      }
      stillWaiting.clear();
      for (const timer of stillTimed.values()) clearTimeout(timer);
      stillTimed.clear();
    };
    window.addEventListener("pagehide", leaving);
    return () => {
      window.removeEventListener("pagehide", leaving);
      for (const row of Array.from(stillWaiting.values())) void latestCommit.current(row);
    };
  }, [workspaceSlug]);

  return { pending, start };
}
