/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * When a task is deleted, the server deletes its sub-tasks too (the cover of a video among them), but Plane's
 * interface took away only the task itself: the cover stayed on the open board until a reload (riprova of the
 * pezzo 9, giro 2, segnalazione 3). These are the tasks to take away with it.
 */

type TTaskLite = { id: string; parent_id?: string | null };

/** The ids of the sub-tasks of a task, and of theirs, among the tasks already loaded. */
export function deletedWithTask(tasks: Record<string, TTaskLite | undefined>, taskId: string): string[] {
  const found: string[] = [];
  const queue = [taskId];
  while (queue.length > 0) {
    const parent = queue.shift();
    for (const task of Object.values(tasks)) {
      if (task && task.parent_id === parent && !found.includes(task.id) && task.id !== taskId) {
        found.push(task.id);
        queue.push(task.id);
      }
    }
  }
  return found;
}
