/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Every notice that Atlante writes has its own Italian sentence in the inbox, never the name of the field
// (zeta3-progetti#48: "Atlante updated atlante client reminder to ...").
import { ATLANTE_NOTIFICATION_CONTENT_MAP } from "@/atlante/notifications";

// The fields of the notices written on the server (apps/api/plane/atlante: phases.py, approvals.py, rules.py).
const SERVER_FIELDS = [
  "atlante_phase",
  "atlante_to_assign",
  "atlante_client_reminder",
  "atlante_silent_consent",
  "atlante_client_late",
  "atlante_rule",
];

describe("avvisi di Atlante nella posta in arrivo", () => {
  it.each(SERVER_FIELDS)("%s ha una frase in italiano", (field) => {
    const handler = ATLANTE_NOTIFICATION_CONTENT_MAP[field];
    expect(handler).toBeDefined();
    const content = handler!({ field, newValue: "Approvazione cliente", oldValue: "", verb: "updated" });
    expect(String(content.action)).not.toMatch(/atlante|updated/i);
    expect(content.value).toBe("Approvazione cliente");
  });
});
