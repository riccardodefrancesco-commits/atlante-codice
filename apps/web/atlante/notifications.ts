/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TNotificationContentMap } from "@/components/workspace-notifications/sidebar/notification-card/content";

/** The inbox notices of the phase rules (request 11, "avviso a chi viene dopo"), written by the
 * "Atlante" automation: "Atlante ti ha dato la task nella fase In montaggio." */
export const ATLANTE_NOTIFICATION_CONTENT_MAP: TNotificationContentMap = {
  atlante_phase: ({ newValue }) => ({ action: "ti ha dato la task nella fase", value: newValue, showConnector: false }),
  // In "Girato" who has the phase chooses the editor and the urgency (pezzo 9).
  atlante_choose_role: ({ newValue }) => ({
    action: "ti chiede di scegliere editor e urgenza nella fase",
    value: newValue,
    showConnector: false,
  }),
  atlante_to_assign: ({ newValue }) => ({
    action: "ti segnala una task da assegnare nella fase",
    value: newValue,
    showConnector: false,
  }),
  // The morning job of the client's approvals (assaggio F), with the phase the task is in (zeta3-progetti#48).
  atlante_client_reminder: ({ newValue }) => ({
    action: "ti ricorda di sollecitare il cliente nella fase",
    value: newValue,
    showConnector: false,
  }),
  atlante_silent_consent: ({ newValue }) => ({
    action: "ti segnala un silenzio-assenso da confermare nella fase",
    value: newValue,
    showConnector: false,
  }),
  atlante_client_late: ({ newValue }) => ({
    action: "ti segnala che serve ancora il sì del cliente nella fase",
    value: newValue,
    showConnector: false,
  }),
  // The automatic rules valid for many projects (assaggio C): "Atlante ti ricorda: consegna il 28 ottobre 2026."
  atlante_rule: ({ newValue }) => ({ action: "ti ricorda:", value: newValue, showConnector: false }),
  // The Revisioni section (screen 10): every reviewer has looked. With corrections who corrects can start
  // ("Atlante ti dice che hanno guardato tutti e puoi correggere: 4 correzioni"); without, who corrects hears
  // that the task can go on (release 0.5: in "Revisione interna" the executor is who corrects).
  atlante_can_fix: ({ newValue }) => ({
    action: "ti dice che hanno guardato tutti e puoi correggere:",
    value: newValue,
    showConnector: false,
  }),
  atlante_all_seen: ({ newValue }) => ({
    action: "ti segnala che hanno guardato tutti, senza correzioni, nella fase",
    value: newValue,
    showConnector: false,
  }),
  // Release 0.5: a reviewer has a work to look at ("Atlante ti chiede di guardare la task nella fase Revisione interna").
  atlante_to_review: ({ newValue }) => ({
    action: "ti chiede di guardare la task nella fase",
    value: newValue,
    showConnector: false,
  }),
};
