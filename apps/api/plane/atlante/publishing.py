# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""Plane's "Pubblica progetto" is off in Atlante (Rick, 16 November 2026; docs/decisioni.md of zeta3-progetti).

A project published on the web would be seen by whoever has the link, outside Atlante's permissions: the portal of
the clients is Atlante's own, with release 0.10. The entry is hidden in the menus (hidden-features.ts) and here the
server refuses to publish, whoever asks. Plane's class stays as it is: this one answers on Plane's own addresses,
registered before Plane's (override_urls.py). Reading stays (the interface asks whether a project is published) and
so does taking a publication away, in case one was made before this rule."""

from rest_framework import status
from rest_framework.response import Response

from plane.app.views import DeployBoardViewSet

REFUSED = "In Atlante i progetti non si pubblicano sul web."
# Always True in Atlante. Only Plane's own tests of the publication (plane/tests/contract/app/conftest.py) turn it
# off, to keep checking Plane's code, which stays in the copy: no request and no setting of the server can.
PUBLISHING_REFUSED = True


class AtlanteDeployBoardViewSet(DeployBoardViewSet):
    """Plane's publication of a project: read and delete as Plane does, never create or change."""

    def create(self, request, slug, project_id):
        if not PUBLISHING_REFUSED:
            return super().create(request, slug=slug, project_id=project_id)
        return Response({"error": REFUSED}, status=status.HTTP_403_FORBIDDEN)

    def update(self, request, *args, **kwargs):
        # A change (PATCH) ends here too: the framework passes it on to this method.
        if not PUBLISHING_REFUSED:
            return super().update(request, *args, **kwargs)
        return Response({"error": REFUSED}, status=status.HTTP_403_FORBIDDEN)

    def partial_update(self, request, *args, **kwargs):
        if not PUBLISHING_REFUSED:
            return super().partial_update(request, *args, **kwargs)
        return Response({"error": REFUSED}, status=status.HTTP_403_FORBIDDEN)
