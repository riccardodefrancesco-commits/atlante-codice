# Server di prova del collaudo online

Il server su cui Alessandra, Virginia e Giulia provano Atlante (documenti `docs/collaudo-0.3.md` e `docs/collaudo-0.5.md` in `zeta3-progetti`, sezione 1). Solo dati inventati, per poche persone e poche settimane: i punti del livello 2 di `docs/regole/sicurezza.md` rimandati qui (accesso con Google, verifica in due passaggi, copie di sicurezza, avvisi automatici, limite dei file, mittente delle email) restano obbligatori prima di qualsiasi dato vero.

| File                          | A cosa serve                                                                                                                                                                                                                |
| ----------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `prepara-server.sh`           | Mette in ordine un Ubuntu 24.04 nuovo: utente `atlante` con chiave, firewall, aggiornamenti automatici, Docker; poi chiude SSH                                                                                              |
| `crea-segreti.sh`             | Scrive sul server le password interne (database, code, archivio file) in `.env`, `api.env`, `live.env`: casuali, mai in git                                                                                                 |
| `docker-compose.collaudo.yml` | Atlante costruito dal nostro codice: interfaccia costruita, una sola porta verso internet (il proxy), tutto il resto senza porte                                                                                            |
| `Caddyfile`                   | Il proxy: HTTPS con certificato automatico, pannello amministratore e registrazione chiusi verso internet                                                                                                                   |
| `installa.sh`                 | Dal Mac: su un server già acceso controlla che niente sia pubblicato sul web e copia il database; poi copia il codice salvato, costruisce, avvia e la prima volta crea "Zeta3 Collaudo" (con `--nuovo-giro`, un giro nuovo) |
| `controlla-server.sh`         | Dal Mac: i punti di sicurezza, ognuno con il suo esito, la prova di ogni riga di "Cosa deve succedere", i lavori pianificati e un'esportazione CSV vera                                                                     |
| `controlla-accessi.sh`        | Dal Mac, anche da solo (punto 11 di `controlla-server.sh`): 15 accessi sbagliati con indirizzi finti si fermano lo stesso; un file senza link firmato dà errore                                                             |

## I passi

1. **Rick** compra il server (Unione Europea, dentro i 50 € al mese: per il collaudo un Cloud VPS O4A8 di Aruba, in Italia) con Ubuntu 24.04 e la chiave pubblica `~/.ssh/atlante_collaudo.pub` del Mac; aggiunge su Register.it il record A di `collaudo.zeta3.it` con l'indirizzo IP del server.
2. **Claude Code**, dal Mac. Prima in `~/.ssh/config` due nomi brevi con l'IP e la chiave `~/.ssh/atlante_collaudo`: `atlante-collaudo-root` (utente root, solo per questo passo) e `atlante-collaudo` (utente `atlante`). Poi:
   ```sh
   scp atlante/server/prepara-server.sh atlante-collaudo-root:/root/
   # 10-15 minuti di aggiornamenti: staccato dal collegamento, finisce anche se si interrompe
   ssh atlante-collaudo-root 'nohup sh /root/prepara-server.sh utente > /root/prepara-utente.log 2>&1 < /dev/null &'
   ssh atlante-collaudo-root tail -1 /root/prepara-utente.log   # aspettare la riga "Fatto: ..."
   ssh atlante-collaudo sudo true                                 # deve funzionare prima di chiudere
   ssh atlante-collaudo-root sh /root/prepara-server.sh chiudi
   ssh atlante-collaudo sudo systemctl reboot                     # il sistema aggiornato riparte
   ```
   Fatto il 26 ottobre sul VPS Aruba O4A8 (Ubuntu 24.04): Aruba ha già il firewall acceso con solo SSH e fail2ban, che blocca chi prova a indovinare l'accesso.
3. `sh atlante/script/pubblica-codice.sh <versione>` (solo controlli), poi con `--pubblica`: il codice della versione nel repository pubblico `atlante-codice`, a cui rimanda "Informazioni su Atlante". La prima volta era `0.3.0-alfa`.
4. `sh atlante/server/installa.sh atlante-collaudo collaudo.zeta3.it`: le persone del collaudo arrivano dal file `atlante/locale/credenziali-prova.md` attraverso SSH e non si scrivono mai sul disco del server.
5. `sh atlante/server/controlla-server.sh atlante-collaudo collaudo.zeta3.it`: la lista per Rick, punto per punto. Solo con tutto "OK" Rick manda le credenziali.

Il pannello amministratore (`/god-mode`) da internet non esiste; serve solo a Claude Code, con il tunnel: `ssh -L 8080:127.0.0.1:8080 atlante-collaudo`, poi `http://localhost:8080/god-mode/`.

Mai copiare il database del Mac sul server: i dati li crea da zero `atlante_dati_collaudo`, e non si rilancia durante la prova. Per un secondo giro, dopo le correzioni: `installa.sh` con `--nuovo-giro` (sotto), che archivia il primo (rinominato, senza membri, progetti archiviati, così i lavori del mattino non lo toccano più) e non cancella niente.

## Aggiornare il server già acceso

Solo quando lo decide Rick, mai durante una prova. Esempio: dalla 0.3.0 alfa alla 0.5.4 alfa, con un giro nuovo dei dati. Tutto dal Mac, dalla cartella principale di atlante (`~/Sviluppo/atlante`, dove c'è `atlante/locale/credenziali-prova.md`), sul commit della versione, senza modifiche non salvate.

1. **Prima, sul server com'è:** `sh atlante/server/controlla-server.sh atlante-collaudo collaudo.zeta3.it`. Conta il punto 12: niente pubblicato sul web. Se c'è qualcosa, si toglie dal menu del progetto adesso: dopo l'aggiornamento la voce non c'è più. I punti nuovi (13-15) sul server vecchio possono dire NO: si guardano dopo. `installa.sh` rifà da solo il controllo del punto 12 e si ferma se c'è qualcosa di pubblicato.
2. **Il codice pubblico:** `sh atlante/script/pubblica-codice.sh 0.5.4-alfa`, poi con `--pubblica`. La versione che gira e quella pubblicata devono essere la stessa (licenza AGPL).
3. **L'aggiornamento:** `sh atlante/server/installa.sh atlante-collaudo collaudo.zeta3.it --nuovo-giro` (senza `--nuovo-giro` se lo spazio di prova resta quello di prima). In ordine:
   - **copia del database** con `pg_dump`, dopo aver visto che sul disco del server c'è posto, e controllata leggendola tutta con `pg_restore`: sul server in `~/atlante/copie/`, sul Mac in `atlante/locale/copie/collaudo/` (mai in git), le ultime 5 in tutti e due, leggibili solo dal proprietario. Una copia contiene quello che c'è nel database, anche le email delle persone, le loro password cifrate, le sessioni aperte e le chiavi API: non si manda a nessuno e non si mette in cartelle condivise. Il nome dice quando e da quale versione: `atlante-AAAA-MM-GG-hhmmss-<commit di prima>.dump`. Senza la copia non si va avanti;
   - il codice nuovo, tenendo i segreti; il codice di prima resta in `~/atlante/vecchio` fino all'aggiornamento dopo;
   - le impostazioni nuove dei segreti (`crea-segreti.sh` aggiunge solo quelle che mancano);
   - la costruzione e le migrazioni (dalla 0.3 alla 0.5.4: 22 nostre, quattro cambiano i dati);
   - con `--nuovo-giro`, lo spazio di prima archiviato e "Zeta3 Collaudo" nuovo, con le date contate da oggi.
4. **Dopo:** `sh atlante/server/controlla-server.sh atlante-collaudo collaudo.zeta3.it`, tutto "OK". Il punto 11 (`controlla-accessi.sh`) si può rilanciare da solo; dopo, per un minuto, gli accessi da questo Mac sono fermati: è il limite che funziona. Il punto 14 fa un'esportazione vera e la toglie.
5. **La diagnosi del server** (`atlante/script/diagnosi.sh` è quella del Mac):
   ```sh
   ssh atlante-collaudo 'cd ~/atlante/codice/atlante/server && docker compose -f docker-compose.collaudo.yml ps && df -h / && cat ~/atlante/codice/VERSIONE'
   ssh atlante-collaudo 'cd ~/atlante/codice/atlante/server && docker compose -f docker-compose.collaudo.yml logs --since 1h api worker beat-worker | grep -iE "error|exception" | tail -20'
   ```
   Tutti i servizi "running" (il `migrator` "exited (0)"), disco sotto l'80%, la versione è il commit nuovo, nessun errore nuovo.
6. Rick manda il via; nel registro di prova si scrivono versione, commit e nome della copia del database.

### Tornare indietro

Solo se l'aggiornamento non funziona e Rick è d'accordo: si perde tutto quello che è successo sul server dopo la copia.

```sh
ssh atlante-collaudo
cd ~/atlante && mv codice "non-riuscito-$(date +%Y%m%d-%H%M)" && mv vecchio codice
cd ~/atlante/codice/atlante/server
S="docker compose -f docker-compose.collaudo.yml"
$S stop && $S start plane-db
$S exec -T plane-db sh -c 'dropdb -U "$POSTGRES_USER" --force "$POSTGRES_DB" && createdb -U "$POSTGRES_USER" "$POSTGRES_DB"' &&
	$S exec -T plane-db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --exit-on-error --single-transaction' < ~/atlante/copie/<la copia di prima>.dump &&
	$S up -d --build --remove-orphans
```

Il ripristino è tutto o niente: al primo errore si ferma, il database resta vuoto e Atlante spento, senza ripartire a metà. Poi `controlla-server.sh` come al punto 4. Se sul server la copia non c'è più, si manda quella del Mac: `scp atlante/locale/copie/collaudo/<copia>.dump atlante-collaudo:atlante/copie/`.
