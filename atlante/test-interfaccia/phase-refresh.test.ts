/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// After a phase change the server picked executors and deadline: the screen reads them back.
vi.mock("@/services/issue/issue.service", () => ({
  IssueService: class {
    retrieve = async () => ({
      id: "t1",
      assignee_ids: ["elena"],
      target_date: "2026-10-23",
      state_id: "montaggio",
      name: "Reel",
    });
  },
}));

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { ATLANTE_SHOW_START_DATE } from "@/atlante/hidden-features";
import {
  approvalKey,
  materialsKey,
  refreshAfterPhaseChange,
  refreshBoard,
  reviewsKey,
  sheetKey,
  taskChoicesKey,
} from "@/atlante/store/phase-refresh";

const fakeRoot = () => {
  const issues: Record<string, Record<string, unknown>> = {
    t1: { id: "t1", assignee_ids: ["dario"], target_date: "2026-10-30", name: "Reel" },
  };
  const calls: unknown[] = [];
  return {
    issues,
    calls,
    root: {
      issues: {
        getIssueById: (id: string) => issues[id],
        updateIssue: (id: string, data: Record<string, unknown>) => {
          issues[id] = { ...issues[id], ...data };
        },
      },
      issueDetail: {
        activity: { fetchActivities: async (...args: string[]) => calls.push(["history", ...args]) },
      },
    },
  };
};

describe("dopo il cambio di fase", () => {
  it("mostra subito esecutori e scadenza scelti dalla regola, e la riga nello storico", async () => {
    const { root, issues, calls } = fakeRoot();
    const moved: unknown[] = [];
    const reloaded: string[] = [];
    await refreshAfterPhaseChange(root as never, "zeta3-prova", "p1", "t1", {
      updateIssueList: (after, before) => moved.push([before?.assignee_ids, after?.assignee_ids]),
      revalidate: (key) => reloaded.push(key),
    });
    expect(issues.t1).toMatchObject({
      assignee_ids: ["elena"],
      target_date: "2026-10-23",
      state_id: "montaggio",
      name: "Reel",
    });
    // The task moves to its new group in a list grouped by executor.
    expect(moved).toEqual([[["dario"], ["elena"]]]);
    expect(calls).toEqual([["history", "zeta3-prova", "p1", "t1"]]);
    // The rows of the task (responsible person, roles, phase rule), the client's approval and materials are read again.
    expect(reloaded).toEqual([
      taskChoicesKey("t1"),
      approvalKey("t1"),
      materialsKey("t1"),
      reviewsKey("t1"),
      sheetKey("t1"),
    ]);
  });

  it("rilegge le sotto-task già a schermo: la copertina di un video annullato si aggiorna subito", async () => {
    const { root, calls } = fakeRoot();
    const loaded: Record<string, string[] | undefined> = { t1: ["copertina"] };
    const withSubTasks = {
      ...root,
      issueDetail: {
        ...root.issueDetail,
        subIssues: {
          subIssuesByIssueId: (id: string) => loaded[id],
          fetchSubIssues: async (...args: string[]) => calls.push(["sotto-task", ...args]),
        },
      },
    };
    await refreshAfterPhaseChange(withSubTasks as never, "zeta3-prova", "p1", "t1", { revalidate: () => undefined });
    expect(calls).toContainEqual(["sotto-task", "zeta3-prova", "p1", "t1"]);

    // A task without sub-tasks on screen asks nothing more.
    calls.length = 0;
    loaded.t1 = undefined;
    await refreshAfterPhaseChange(withSubTasks as never, "zeta3-prova", "p1", "t1", { revalidate: () => undefined });
    expect(calls).toEqual([["history", "zeta3-prova", "p1", "t1"]]);
  });

  it("nella riga della sotto-task non c'è la Data di inizio: resta la Consegna (glossario)", () => {
    const row = readFileSync(
      fileURLToPath(
        new URL(
          "../../apps/web/components/issues/issue-detail-widgets/sub-issues/issues-list/properties.tsx",
          import.meta.url
        )
      ),
      "utf8"
    );
    expect(row).toContain("shouldRenderProperty={() => ATLANTE_SHOW_START_DATE && !isDateRangeEnabled}");
    expect(ATLANTE_SHOW_START_DATE).toBe(false);
  });
});

describe("La bacheca riletta dopo una task nuova o una scelta della scheda (pezzo 9, giro 2)", () => {
  it("rilegge la bacheca del progetto sullo schermo e la Sfera", () => {
    const fetched: string[] = [];
    const matches: ((key: unknown) => boolean)[] = [];
    const root = {
      rootStore: { router: { projectId: "gmpv" } },
      projectIssues: {
        fetchIssuesWithExistingPagination: (slug: string, project: string) => fetched.push(`${slug}/${project}`),
      },
    };
    refreshBoard(root, "zeta3", "gmpv", { revalidate: (match) => matches.push(match) });
    expect(fetched).toEqual(["zeta3/gmpv"]);
    expect(matches[0](["ATLANTE_SFERA", "zeta3", undefined])).toBe(true);
    expect(matches[0](["ATLANTE_HOME", "zeta3"])).toBe(false);
  });

  it("non tocca la bacheca di un altro progetto", () => {
    const fetched: string[] = [];
    const root = {
      rootStore: { router: { projectId: "albv" } },
      projectIssues: { fetchIssuesWithExistingPagination: (slug: string, project: string) => fetched.push(project) },
    };
    refreshBoard(root, "zeta3", "gmpv", { revalidate: () => undefined });
    expect(fetched).toEqual([]);
  });
});
