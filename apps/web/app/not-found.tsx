/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import Link from "next/link";
// ui
import { Button } from "@makeplane/propel/components/button";
// images
import Image404 from "@/app/assets/404.svg?url";
// types
import type { Route } from "./+types/not-found";

export const meta: Route.MetaFunction = () => [
  { title: "404 - Pagina non trovata" }, // ATLANTE: in Italian
  { name: "robots", content: "noindex, nofollow" },
];

function PageNotFound() {
  return (
    <div className={`h-screen w-full overflow-hidden bg-surface-1`}>
      <div className="grid h-full place-items-center p-4">
        <div className="space-y-8 text-center">
          <div className="relative mx-auto h-60 w-60 lg:h-80 lg:w-80">
            {/* ATLANTE: in Italian */}
            <img src={Image404} className="h-full w-full object-contain" alt="404 - Pagina non trovata" />
          </div>
          <div className="space-y-2">
            {/* ATLANTE: in Italian */}
            <h3 className="text-16 font-semibold">Questa pagina non c&apos;è.</h3>
            <p className="text-13 text-secondary">
              L&apos;indirizzo è sbagliato, oppure la pagina è stata tolta o ha cambiato nome.
            </p>
          </div>
          <div className="flex justify-center">
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label="Vai alla Home" // ATLANTE: in Italian
              nativeButton={false}
              render={<Link href="/" />}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

export default PageNotFound;
