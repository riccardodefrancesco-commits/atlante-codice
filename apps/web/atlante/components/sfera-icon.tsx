/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The icon of the Sfera di cristallo (compito 03, pezzo 4; design-system/sorgenti/sfera-di-cristallo.svg of
 * zeta3-progetti, version A chosen by Rick on 29 October). Drawing: crystal-ball of Tabler Icons 3.24, MIT license,
 * Copyright (c) 2020-2024 Pawel Kuna. Redrawn on the 16 px grid with the stroke of Plane's icons (1.25 px, round
 * ends) and turned into a filled shape, so it is as thick as the other icons of the menu.
 */

import type { FC } from "react";
import type { ISvgIcons } from "@plane/blocks/icons";

const PATH =
  "M12.581 11.155Q12.651 11.214 12.718 11.281Q13.293 11.855 13.293 12.666Q13.293 13.478 12.718 14.052Q12.144 14.626 11.333 14.625L4.666 14.625Q3.855 14.625 3.281 14.052Q2.708 13.478 2.708 12.667L2.708 12.666Q2.708 11.855 3.281 11.281Q3.349 11.214 3.419 11.155Q2.139 9.661 2.048 7.596Q1.935 5.053 3.695 3.214Q5.455 1.375 8 1.375Q10.545 1.375 12.305 3.214Q14.065 5.053 13.952 7.596Q13.861 9.661 12.581 11.155ZM4.717 10.708L11.283 10.708Q12.62 9.425 12.703 7.54Q12.792 5.531 11.402 4.078Q10.011 2.625 8 2.625Q5.989 2.625 4.598 4.078Q3.208 5.531 3.297 7.54Q3.38 9.425 4.717 10.708ZM7.333 5.292Q5.958 5.292 5.958 6.667Q5.958 6.791 5.91 6.906Q5.863 7.021 5.775 7.109Q5.687 7.197 5.572 7.244Q5.457 7.292 5.333 7.292Q5.209 7.292 5.094 7.244Q4.979 7.197 4.891 7.109Q4.803 7.021 4.756 6.906Q4.708 6.791 4.708 6.667Q4.708 4.042 7.333 4.042Q7.457 4.042 7.572 4.09Q7.687 4.137 7.775 4.225Q7.863 4.313 7.91 4.428Q7.958 4.543 7.958 4.667Q7.958 4.791 7.91 4.906Q7.863 5.021 7.775 5.109Q7.687 5.197 7.572 5.244Q7.457 5.292 7.333 5.292ZM4.547 11.967Q4.329 12.002 4.165 12.165Q3.958 12.373 3.958 12.666L3.958 12.667Q3.958 12.96 4.165 13.168Q4.373 13.375 4.666 13.375L11.333 13.375Q11.627 13.375 11.835 13.168Q12.043 12.96 12.043 12.666Q12.043 12.373 11.835 12.165Q11.671 12.002 11.454 11.967Q11.449 11.967 11.444 11.966Q11.438 11.966 11.433 11.965Q11.428 11.964 11.422 11.963Q11.417 11.963 11.412 11.962Q11.374 11.958 11.334 11.958L4.666 11.958Q4.626 11.958 4.587 11.962Q4.582 11.963 4.577 11.963Q4.572 11.964 4.567 11.965Q4.562 11.966 4.557 11.966Q4.552 11.967 4.547 11.967Z";

export const AtlanteSferaIcon: FC<ISvgIcons> = ({ className }) => (
  <svg viewBox="0 0 16 16" fill="none" className={className} aria-hidden data-atlante="sfera-icon">
    <path fill="currentColor" fillRule="evenodd" clipRule="evenodd" d={PATH} />
  </svg>
);
