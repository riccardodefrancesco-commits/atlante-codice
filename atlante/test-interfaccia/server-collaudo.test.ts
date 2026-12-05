/**
 * Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 *
 * The kit of the test server (atlante/server), before updating it from 0.3 to 0.5.4 (zeta3-progetti,
 * docs/collaudo-0.5.md, section 1, "Cosa manca"). The scripts run for real, on this Mac, against a server
 * made of folders: `ssh` runs the command here with the server's folder as home, `docker` answers as the
 * containers would and writes down every call, `git` gives a small saved tree. Nothing leaves the Mac.
 */

import { execFileSync } from "node:child_process";
import {
  chmodSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  readdirSync,
  statSync,
  utimesSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const ROOT = fileURLToPath(new URL("../../", import.meta.url));
const INSTALLA = `${ROOT}atlante/server/installa.sh`;
const CONTROLLA = `${ROOT}atlante/server/controlla-server.sh`;

const FAKE_SSH = `#!/bin/sh
# The "server": the command runs here, with the server's folder as home.
while [ $# -gt 0 ]; do case "$1" in -o) shift 2 ;; -*) shift ;; *) break ;; esac; done
shift
cd "$FINTO_SERVER" && HOME="$FINTO_SERVER" exec sh -c "$*"
`;

const FAKE_GIT = `#!/bin/sh
case "$1" in
	rev-parse) if [ "$2" = --show-toplevel ]; then echo "$FINTO_REPO"; else echo nuovo12; fi ;;
	status) ;;
	archive) tar -cf - -C "$FINTO_ALBERO" . ;;
esac
`;

const FAKE_DOCKER = `#!/bin/sh
# The containers: every call written down; the answers as Docker Compose would give them.
echo "docker $*" >> "$FINTO_REGISTRO"
if [ "$1" = volume ]; then
	for volume in \${FINTO_VOLUMI-}; do echo "$volume"; done
	exit 0
fi
[ "$1" = compose ] || exit 0
shift
while [ $# -gt 0 ]; do case "$1" in -f | -p) shift 2 ;; *) break ;; esac; done
comando=$1
shift
case "$comando" in
	ps) for servizio in \${FINTO_ACCESI-plane-db api worker beat-worker proxy}; do echo "$servizio"; done ;;
	exec)
		[ "$1" = -T ] && shift
		servizio=$1
		shift
		case "$servizio $*" in
			"plane-db sh -c"*pg_database_size*) echo "\${FINTO_DIMENSIONE:-1000}" ;;
			"plane-db sh -c"*pg_dump*) printf 'PGDMP copia finta del database\\n' ;;
			"plane-db pg_restore"*) cat > /dev/null; exit "\${FINTO_RESTORE:-0}" ;;
			*atlante_dati_collaudo*) cat > /dev/null; echo "Creato 'Zeta3 Collaudo' ($*)" ;;
			*--togli-esportazione*) echo "\${FINTO_TOLTA:-tolta}" ;;
			*--esportazione*) echo "\${FINTO_ESPORTAZIONE:-esportazione 0a1b2c3d $FINTO_LINK}" ;;
			*DeployBoard*) echo '{"levelname": "INFO"}'; echo "pubblicati \${FINTO_PUBBLICATI:-0}" ;;
			*zeta3-collaudo*) exit "\${FINTO_SPAZIO:-1}" ;;
		esac
		;;
esac
exit 0
`;

const FAKE_CURL = `#!/bin/sh
# The internet: every address answers 404, unless the test says otherwise; the signed link of the export gives
# the zip of the test.
codice=\${FINTO_HTTP:-404}
formato=""
uscita=""
indirizzo=""
while [ $# -gt 0 ]; do
	case "$1" in
		-w) formato=$2; shift 2 ;;
		-o) uscita=$2; shift 2 ;;
		-b | -c | -d | -H | -X | -D | --max-time | --data-urlencode) shift 2 ;;
		-*) shift ;;
		*) indirizzo=$1; shift ;;
	esac
done
case "$indirizzo" in
	*/live/pdf-export*) codice=\${FINTO_PDF:-404} ;;
	*/live/convert-document*) codice=\${FINTO_CONVERTI:-401} ;;
	"\${FINTO_LINK:-nessuno}")
		codice=\${FINTO_LINK_CODICE:-200}
		[ "$codice" = 200 ] && [ -n "$uscita" ] && cp "$FINTO_ZIP" "$uscita"
		;;
esac
case "$formato" in *http_code*) printf '%s' "$codice" ;; esac
exit 0
`;

/** Network tools that must never reach the network from a test. */
const OFFLINE = ["nc", "whois", "openssl", "sudo"];

type World = { base: string; server: string; repo: string; log: string; env: NodeJS.ProcessEnv };

/** A Mac with the repository, a server with (or without) Atlante already installed, and the fake commands. */
function world(installed: { version?: string } | null = { version: "vecchio9" }): World {
  const base = mkdtempSync(join(tmpdir(), "atlante-kit-"));
  const bin = join(base, "bin");
  const server = join(base, "server");
  const repo = join(base, "mac");
  const tree = join(base, "albero");
  for (const folder of [bin, server, `${repo}/atlante/locale`, `${tree}/atlante/server`]) {
    mkdirSync(folder, { recursive: true });
  }
  for (const [name, text] of [
    ["ssh", FAKE_SSH],
    ["git", FAKE_GIT],
    ["docker", FAKE_DOCKER],
    ["curl", FAKE_CURL],
    ...OFFLINE.map((tool) => [tool, "#!/bin/sh\nexit 1\n"]),
  ]) {
    writeFileSync(join(bin, name), text);
    chmodSync(join(bin, name), 0o755);
  }
  writeFileSync(`${tree}/atlante/server/crea-segreti.sh`, "exit 0\n");
  writeFileSync(`${repo}/atlante/locale/credenziali-prova.md`, "| rick | rick@collaudo.esempio.it |\n");
  if (installed) {
    mkdirSync(`${server}/atlante/codice/atlante/server`, { recursive: true });
    writeFileSync(`${server}/atlante/codice/VERSIONE`, `${installed.version}\n`);
    writeFileSync(`${server}/atlante/codice/atlante/server/.env`, "SEGRETO=1\n");
  }
  const log = join(base, "registro.txt");
  writeFileSync(log, "");
  const env = {
    PATH: `${bin}:/usr/bin:/bin:/usr/sbin:/sbin`,
    HOME: join(base, "casa-sul-mac"),
    FINTO_SERVER: server,
    FINTO_REPO: repo,
    FINTO_ALBERO: tree,
    FINTO_REGISTRO: log,
  };
  return { base, server, repo, log, env };
}

function run(w: World, script: string, args: string[], extra: NodeJS.ProcessEnv = {}) {
  try {
    const out = execFileSync("sh", [script, ...args], {
      cwd: w.repo,
      env: { ...w.env, ...extra },
      encoding: "utf8",
      stdio: ["ignore", "pipe", "pipe"],
    });
    return { code: 0, out };
  } catch (error) {
    const failed = error as { status: number; stdout: string; stderr: string };
    return { code: failed.status, out: `${failed.stdout}${failed.stderr}` };
  }
}

const calls = (w: World) => readFileSync(w.log, "utf8").split("\n").filter(Boolean);
const mode = (path: string) => statSync(path).mode & 0o777;
const dumps = (folder: string) => (existsSync(folder) ? readdirSync(folder).filter((f) => f.endsWith(".dump")) : []);

describe("installa.sh: the copy of the database before the update (punto 2)", () => {
  it("on a running server copies the database before building, on the server and on the Mac, only for the owner", () => {
    const w = world();
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"]);
    expect(code, out).toBe(0);

    const onServer = dumps(`${w.server}/atlante/copie`);
    expect(onServer).toHaveLength(1);
    expect(onServer[0]).toMatch(/^atlante-\d{4}-\d{2}-\d{2}-\d{6}-vecchio9\.dump$/);
    const copy = `${w.server}/atlante/copie/${onServer[0]}`;
    expect(readFileSync(copy, "utf8")).toContain("PGDMP");
    expect(mode(copy)).toBe(0o600);
    expect(mode(`${w.server}/atlante/copie`)).toBe(0o700);

    const onMac = `${w.repo}/atlante/locale/copie/collaudo/${onServer[0]}`;
    expect(readFileSync(onMac, "utf8")).toBe(readFileSync(copy, "utf8"));
    expect(mode(onMac)).toBe(0o600);
    expect(mode(`${w.repo}/atlante/locale/copie/collaudo`)).toBe(0o700);

    // The copy comes first, checked by pg_restore, and only then the build that runs the migrations.
    const order = calls(w);
    const dump = order.findIndex((line) => line.includes("pg_dump"));
    const check = order.findIndex((line) => line.includes("pg_restore -f /dev/null"));
    const build = order.findIndex((line) => line.includes("up -d --build"));
    expect(dump).toBeGreaterThanOrEqual(0);
    expect(check).toBeGreaterThan(dump);
    expect(build).toBeGreaterThan(check);
    expect(readFileSync(`${w.server}/atlante/codice/VERSIONE`, "utf8").trim()).toBe("nuovo12");
    expect(readFileSync(`${w.server}/atlante/codice/atlante/server/.env`, "utf8")).toBe("SEGRETO=1\n");
  });

  it("keeps the last 5 copies on the server", () => {
    const w = world();
    mkdirSync(`${w.server}/atlante/copie`, { recursive: true });
    for (let day = 1; day <= 6; day += 1) {
      const old = `${w.server}/atlante/copie/atlante-2026-11-0${day}-120000-vecchio.dump`;
      writeFileSync(old, "PGDMP vecchia");
      utimesSync(old, new Date(2026, 10, day), new Date(2026, 10, day));
    }
    expect(run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"]).code).toBe(0);
    const kept = dumps(`${w.server}/atlante/copie`).toSorted();
    expect(kept).toHaveLength(5);
    expect(kept.filter((name) => name.includes("vecchio9"))).toHaveLength(1);
    expect(kept).not.toContain("atlante-2026-11-01-120000-vecchio.dump");
  });

  it("keeps the last 5 copies on the Mac too, and no copy cut short", () => {
    const w = world();
    const mac = `${w.repo}/atlante/locale/copie/collaudo`;
    mkdirSync(mac, { recursive: true });
    for (let day = 1; day <= 6; day += 1) {
      const old = `${mac}/atlante-2026-11-0${day}-120000-vecchio.dump`;
      writeFileSync(old, "PGDMP vecchia");
      utimesSync(old, new Date(2026, 10, day), new Date(2026, 10, day));
    }
    writeFileSync(`${mac}/atlante-2026-11-07-120000-vecchio.dump.parziale`, "PGDMP a metà");
    expect(run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"]).code).toBe(0);
    const left = readdirSync(mac);
    expect(left.filter((name) => name.endsWith(".parziale"))).toEqual([]);
    expect(dumps(mac)).toHaveLength(5);
    expect(dumps(mac).filter((name) => name.includes("vecchio9"))).toHaveLength(1);
  });

  it("the first installation has nothing to copy", () => {
    const w = world(null);
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"]);
    expect(code, out).toBe(0);
    expect(out).toContain("Prima installazione");
    expect(calls(w).some((line) => line.includes("pg_dump"))).toBe(false);
    expect(dumps(`${w.server}/atlante/copie`)).toHaveLength(0);
  });

  it("a database without the code folder, or an update stopped halfway, is not a first installation", () => {
    const volume = world(null);
    const fromVolume = run(volume, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"], {
      FINTO_VOLUMI: "server_pgdata server_uploads",
    });
    const halfway = world(null);
    mkdirSync(`${halfway.server}/atlante/vecchio`, { recursive: true });
    const fromFolder = run(halfway, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"]);
    for (const [w, result] of [
      [volume, fromVolume],
      [halfway, fromFolder],
    ] as const) {
      expect(result.code).toBe(1);
      expect(result.out).toContain("senza la copia non aggiorno");
      expect(calls(w).some((line) => line.includes("up -d"))).toBe(false);
      expect(existsSync(`${w.server}/atlante/codice`)).toBe(false);
    }
  });

  it("with the database switched off it stops before touching the code", () => {
    const w = world();
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"], { FINTO_ACCESI: "api proxy" });
    expect(code).toBe(1);
    expect(out).toContain("senza la copia non aggiorno");
    expect(calls(w).some((line) => line.includes("up -d"))).toBe(false);
    expect(readFileSync(`${w.server}/atlante/codice/VERSIONE`, "utf8").trim()).toBe("vecchio9");
  });

  it("without room on the disk of the server for the copy it stops before copying", () => {
    const w = world();
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"], {
      FINTO_DIMENSIONE: "999999999999999999",
    });
    expect(code).toBe(1);
    expect(out).toContain("non c'è posto per la copia");
    expect(calls(w).some((line) => line.includes("pg_dump") || line.includes("up -d"))).toBe(false);
  });

  it("a copy that pg_restore cannot read to the end stops everything, and no copy gets a name", () => {
    const w = world();
    const { code } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"], { FINTO_RESTORE: "1" });
    expect(code).not.toBe(0);
    expect(calls(w).some((line) => line.includes("up -d"))).toBe(false);
    expect(dumps(`${w.server}/atlante/copie`)).toHaveLength(0);
    expect(readdirSync(`${w.server}/atlante/copie`)).toEqual([]); // the copy cut short is gone too
    expect(dumps(`${w.repo}/atlante/locale/copie/collaudo`)).toHaveLength(0);
    expect(readFileSync(`${w.server}/atlante/codice/VERSIONE`, "utf8").trim()).toBe("vecchio9");
  });
});

describe("installa.sh: the second round from the kit (punto 4)", () => {
  const prepared = (w: World) => calls(w).filter((line) => line.includes("atlante_dati_collaudo"));

  it("with --nuovo-giro and Zeta3 Collaudo already there, archives it and creates the new round", () => {
    const w = world();
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it", "--nuovo-giro"], {
      FINTO_SPAZIO: "0",
    });
    expect(code, out).toBe(0);
    expect(out).toContain("Nuovo giro");
    expect(prepared(w)).toHaveLength(1);
    expect(prepared(w)[0]).toContain("atlante_dati_collaudo --nuovo-giro --persone -");
    // The database is copied before the round before is archived.
    const order = calls(w);
    expect(order.findIndex((line) => line.includes("pg_dump"))).toBeLessThan(
      order.findIndex((line) => line.includes("--nuovo-giro"))
    );
  });

  it("without the option the space already there is not touched", () => {
    const w = world();
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"], { FINTO_SPAZIO: "0" });
    expect(code, out).toBe(0);
    expect(out).toContain("non lo tocco");
    expect(prepared(w)).toHaveLength(0);
  });

  it("the first time it creates the space, with or without the option", () => {
    for (const extra of [[], ["--nuovo-giro"]]) {
      const w = world(null);
      const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it", ...extra]);
      expect(code, out).toBe(0);
      expect(prepared(w)).toHaveLength(1);
      expect(prepared(w)[0]).toContain("atlante_dati_collaudo --persone -");
    }
  });

  it("an unknown option stops before anything happens", () => {
    const w = world();
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it", "--nuovo"]);
    expect(code).toBe(1);
    expect(out).toContain("Opzione sconosciuta");
    expect(calls(w)).toHaveLength(0);
  });
});

/** The lines of one point of controlla-server.sh, from its title to the next one. */
function point(out: string, number: number): string[] {
  const lines = out.split("\n");
  const start = lines.findIndex((line) => line.startsWith(`${number}. `));
  const end = lines.findIndex((line, index) => index > start && /^\d+\. /.test(line));
  return lines.slice(start + 1, end === -1 ? undefined : end).filter((line) => /^(OK|NO|\?\?) /.test(line));
}

describe("nothing published on the web, before and after the update (punto 3)", () => {
  it("controlla-server.sh says OK with nothing published, NO otherwise", () => {
    const w = world();
    const clean = run(w, CONTROLLA, ["atlante-collaudo", "collaudo.esempio.it"]);
    expect(point(clean.out, 12)).toEqual(["OK  nessun progetto pubblicato sul web"]);
    const published = run(w, CONTROLLA, ["atlante-collaudo", "collaudo.esempio.it"], { FINTO_PUBBLICATI: "2" });
    expect(published.code).toBe(1);
    expect(point(published.out, 12)).toEqual([
      "NO  2 pubblicati sul web: togli la pubblicazione dal menu del progetto, prima di aggiornare",
    ]);
  });

  it("installa.sh does not update a server with something published, and changes nothing", () => {
    const w = world();
    const { code, out } = run(w, INSTALLA, ["atlante-collaudo", "collaudo.esempio.it"], { FINTO_PUBBLICATI: "1" });
    expect(code).toBe(1);
    expect(out).toContain("togli la");
    expect(calls(w).some((line) => line.includes("pg_dump") || line.includes("up -d"))).toBe(false);
    expect(readFileSync(`${w.server}/atlante/codice/VERSIONE`, "utf8").trim()).toBe("vecchio9");
  });
});

describe("the jobs, a real export and the unused address of the PDF (punto 9)", () => {
  const LINK = "https://collaudo.esempio.it/uploads/export.zip?X-Amz-Signature=firmasegreta";

  /** A zip as the export makes it: with a CSV, or (for the test of a wrong download) without. */
  function zipped(w: World, name: string) {
    const path = join(w.base, "export.zip");
    execFileSync("python3", [
      "-I",
      "-c",
      "import sys, zipfile; zipfile.ZipFile(sys.argv[1], 'w').writestr(sys.argv[2], 'Nome,Fase')",
      path,
      name,
    ]);
    return path;
  }

  function check(extra: NodeJS.ProcessEnv = {}, inside = "zeta3-collaudo.csv") {
    const w = world();
    const result = run(w, CONTROLLA, ["atlante-collaudo", "collaudo.esempio.it"], {
      FINTO_LINK: LINK,
      FINTO_ZIP: zipped(w, inside),
      ...extra,
    });
    const removed = calls(w).filter((line) => line.includes("--togli-esportazione"));
    return { ...result, removed, w };
  }

  it("all in order: both jobs on, the export downloaded from the internet and removed, the PDF closed", () => {
    const { out, removed } = check();
    expect(point(out, 13)).toEqual([
      "OK  lavori in sottofondo accesi (Storico, avvisi, esportazioni)",
      "OK  lavori pianificati accesi: promemoria del dodicesimo giorno, regole del mattino, report del primo del mese",
    ]);
    expect(point(out, 14)).toEqual([
      "OK  esportazione fatta dal server e scaricata da internet con il link firmato: uno zip con il CSV",
    ]);
    expect(removed).toHaveLength(1);
    expect(removed[0]).toContain("--togli-esportazione 0a1b2c3d");
    expect(point(out, 15)).toEqual([
      "OK  il PDF del server delle Pagine non si raggiunge (il PDF lo fa il browser)",
      "OK  la conversione del server delle Pagine vuole la chiave segreta (401 senza)",
    ]);
    expect(out).not.toContain("firmasegreta");
  });

  it("the scheduled jobs switched off are a NO", () => {
    const { code, out } = check({ FINTO_ACCESI: "plane-db api worker proxy" });
    expect(code).toBe(1);
    expect(point(out, 13)[1]).toBe(
      "NO  lavori pianificati spenti (beat-worker): niente promemoria né report del primo del mese"
    );
  });

  it("an export that does not finish says why, and there is nothing to remove", () => {
    const { out, removed } = check({ FINTO_ESPORTAZIONE: "esportazione non-riuscita il-worker-non-risponde" });
    expect(point(out, 14)).toEqual(["NO  l'esportazione non è riuscita: il-worker-non-risponde"]);
    expect(removed).toHaveLength(0);
  });

  it("a link to another address, a refused download or a zip without the CSV are a NO; the export goes anyway", () => {
    const other = check({ FINTO_ESPORTAZIONE: "esportazione 0a1b2c3d http://plane-minio:9000/uploads/x?firmasegreta" });
    expect(point(other.out, 14)).toEqual([
      "NO  il link firmato dell'esportazione non porta a https://collaudo.esempio.it",
    ]);
    expect(other.out).not.toContain("firmasegreta");
    expect(other.removed).toHaveLength(1);

    const refused = check({ FINTO_LINK_CODICE: "403" });
    expect(point(refused.out, 14)).toEqual([
      "NO  l'esportazione è pronta ma il link firmato risponde 403, o lo zip non ha il CSV",
    ]);
    expect(refused.removed).toHaveLength(1);

    const empty = check({}, "leggimi.txt");
    expect(point(empty.out, 14)[0]).toMatch(/^NO {2}l'esportazione è pronta/);
  });

  it("an export not removed is said, with the command to remove it", () => {
    const { out } = check({ FINTO_TOLTA: "non-trovata" });
    expect(point(out, 14)).toEqual([
      "OK  esportazione fatta dal server e scaricata da internet con il link firmato: uno zip con il CSV",
      "??  esportazione di prova non tolta: cd ~/atlante/codice/atlante/server && docker compose -f docker-compose.collaudo.yml exec -T api python manage.py atlante_controllo_server --togli-esportazione 0a1b2c3d",
    ]);
  });

  it("/live/pdf-export open from the internet is a NO, and Caddy closes it", () => {
    const { out } = check({ FINTO_PDF: "200" });
    expect(point(out, 15)).toEqual([
      "NO  /live/pdf-export risponde da internet",
      "OK  la conversione del server delle Pagine vuole la chiave segreta (401 senza)",
    ]);
    const caddy = readFileSync(`${ROOT}atlante/server/Caddyfile`, "utf8");
    expect(caddy).toMatch(/@unused path \/live\/pdf-export \/live\/pdf-export\/\*\n\s*respond @unused 404/);
  });

  it("/live/convert-document/ answering without the shared key is a NO (2 December)", () => {
    const { out } = check({ FINTO_CONVERTI: "200" });
    expect(point(out, 15)).toEqual([
      "OK  il PDF del server delle Pagine non si raggiunge (il PDF lo fa il browser)",
      "NO  /live/convert-document/ risponde da internet senza la chiave segreta",
    ]);
  });
});

describe("the written procedure of the update agrees with the kit (punto 1)", () => {
  const guide = readFileSync(`${ROOT}atlante/server/LEGGIMI.md`, "utf8");
  const update = guide.slice(guide.indexOf("## Aggiornare il server già acceso"));
  const script = readFileSync(INSTALLA, "utf8");

  it("has the section, with every step in order", () => {
    expect(update.length).toBeGreaterThan(0);
    const steps = [
      "controlla-server.sh atlante-collaudo collaudo.zeta3.it",
      "pubblica-codice.sh 0.5.4-alfa",
      "installa.sh atlante-collaudo collaudo.zeta3.it --nuovo-giro",
      "pg_dump",
      "controlla-server.sh atlante-collaudo collaudo.zeta3.it",
      "docker compose -f docker-compose.collaudo.yml ps",
    ];
    let from = 0;
    for (const step of steps) {
      const at = update.indexOf(step, from);
      expect(at, step).toBeGreaterThanOrEqual(from);
      from = at + step.length;
    }
  });

  it("the copies are where installa.sh puts them, and the way back uses them", () => {
    const server = /^COPIE_SERVER="([^"]+)"$/m.exec(script)?.[1];
    const mac = /^COPIE_MAC=(\S+)$/m.exec(script)?.[1];
    expect(server).toBe("~/atlante/copie");
    expect(update).toContain(`\`${server}/\``);
    expect(update).toContain(`\`${mac}/\``);
    expect(update).toContain(
      `pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --exit-on-error --single-transaction' < ${server}/`
    );
    expect(update).toMatch(/--single-transaction' < [^\n]+\.dump &&\n\s*\$S up -d --build/);
    expect(update).toContain("mv vecchio codice");
    expect(script).toContain("mv ~/atlante/codice ~/atlante/vecchio");
  });

  it("does not speak of 0.3 as the version that runs", () => {
    expect(guide).not.toMatch(/provano Atlante 0\.3/);
    expect(guide).not.toContain("pubblica-codice.sh 0.3.0-alfa`");
  });
});
