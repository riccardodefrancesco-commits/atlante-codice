# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Plane's server features that Atlante switches off: hidden, never deleted (the interface ones are in
apps/web/atlante/hidden-features.ts)."""

# The sample project Plane creates in every new workspace: in English, with pictures loaded from
# images.unsplash.com and cdn.jsdelivr.net (point 28 of the rules reviewer). Atlante's projects start from
# its own templates.
SAMPLE_PROJECT_IN_NEW_WORKSPACE = False

# The preview of the links of a task: Plane's server opens every link added to a task, and its icon, to read the
# title (plane/bgtasks/work_item_link_task.py). An outside call nobody decided, seen by the site of the client or of
# anyone (security reviewer, fine 0.5, point 2). Switched off by Rick on 23 November: the link shows with its
# address (or the title written by hand). Switched off, never deleted.
LINK_PREVIEW = False
