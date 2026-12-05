/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { Avatar } from "@makeplane/propel/components/avatar";
import type { AvatarProps } from "@makeplane/propel/components/avatar";
import { getFileURL } from "@plane/utils";
import { useMember } from "@/hooks/store/use-member";
import { avatarName, personInitial } from "@/atlante/person-name";

type Props = {
  /** The person: the name and the photo come from the members of the workspace. */
  id?: string | null;
  /** When the person is not among the members (an old notice): the name the server sent. */
  name?: string;
  avatarUrl?: string | null;
  size?: AvatarProps["size"];
};

/** The photo of a person, or their initial on a color. The color comes from the full name, as in every other place of
 * Atlante: Virginia was blue in the menu of a mention and red in the sheet (second test of the pezzo 5). */
export const AtlantePersonAvatar = observer(function AtlantePersonAvatar(props: Props) {
  const { id, name, avatarUrl, size = "sm" } = props;
  const { getUserDetails } = useMember();
  const person = id ? getUserDetails(id) : undefined;
  const full = avatarName(person) || name || "";
  return (
    <Avatar
      src={getFileURL(avatarUrl ?? person?.avatar_url ?? "")}
      alt={full}
      fallback={personInitial(full)}
      size={size}
      tooltip={false}
    />
  );
});
