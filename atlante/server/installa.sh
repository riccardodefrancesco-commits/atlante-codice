#!/bin/sh
# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
#
# From the Mac: copies Atlante's saved code to the test server, builds it there and starts it. The first time
# it writes the secrets on the server (crea-segreti.sh) and creates "Zeta3 Collaudo" with the people of the
# local credentials file, sent through SSH and never written on the server's disk.
#
#   sh atlante/server/installa.sh atlante-collaudo collaudo.zeta3.it [--nuovo-giro]
#
# With --nuovo-giro, when "Zeta3 Collaudo" is already there: the round before is archived (renamed, without
# members, its projects archived, nothing deleted) and a new "Zeta3 Collaudo" is created, with the dates counted
# from today (atlante_dati_collaudo --nuovo-giro). Without it, the space already there is not touched.
#
# On a server already running, before anything changes, a copy of the database (pg_dump): the migrations of
# the new version change data, and only this copy brings them back. It stays on the server in ~/atlante/copie
# (outside the code folder) and on the Mac in atlante/locale/copie/collaudo (never in git), the last 5 in both;
# readable only by their owner. Without the copy nothing is updated. A copy holds what the database holds: the
# emails of the people, the hashes of their passwords, the open sessions and the API keys.
#
# Never a copy of the Mac's database on the server: the data are created from scratch by atlante_dati_collaudo.

set -eu
cd "$(git rev-parse --show-toplevel)"

SERVER=${1:?"Indica l'accesso, per esempio atlante@203.0.113.10"}
DOMINIO=${2:?"Indica il dominio, per esempio collaudo.zeta3.it"}
case "${3:-}" in
	"") NUOVO_GIRO="" ;;
	--nuovo-giro) NUOVO_GIRO="--nuovo-giro" ;;
	*) echo "Opzione sconosciuta: $3 (c'è solo --nuovo-giro)"; exit 1 ;;
esac
CREDENZIALI=atlante/locale/credenziali-prova.md
COPIE_MAC=atlante/locale/copie/collaudo
COPIE_SERVER="~/atlante/copie"
SERVIZI="cd ~/atlante/codice/atlante/server && docker compose -f docker-compose.collaudo.yml"
CONTA_PUBBLICATI="from plane.db.models import DeployBoard; print('pubblicati', DeployBoard.objects.count())"

if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
	echo "Ci sono modifiche non salvate: sul server va solo codice salvato in git."
	exit 1
fi
COMMIT=$(git rev-parse --short HEAD)

echo "0. Copia del database, prima di cambiare qualcosa."
# "nuovo" only with nothing of Atlante on the server: a database volume or a folder of an update stopped halfway
# without the code folder must not be taken for a first installation (and migrated without a copy).
STATO=$(ssh "$SERVER" "if [ -d ~/atlante/codice ]; then
		if $SERVIZI ps --status running --services | grep -qx plane-db; then echo acceso; else echo spento; fi
	elif [ -e ~/atlante/vecchio ] || [ -e ~/atlante/nuovo ] || docker volume ls -q | grep -q 'pgdata\$'; then echo a-meta
	else echo nuovo; fi")
case "$STATO" in
	nuovo) echo "   Prima installazione: nessun database da copiare." ;;
	a-meta)
		echo "Sul server c'è già un database, o un aggiornamento fermo a metà, ma non la cartella del codice:"
		echo "senza la copia non aggiorno. Guarda atlante/server/LEGGIMI.md, \"Tornare indietro\"."
		exit 1
		;;
	acceso)
		# Nothing published on the web (Rick, 16 November): after the update the menu item that unpublishes is gone.
		PUBBLICATI=$(ssh "$SERVER" "$SERVIZI exec -T api python manage.py shell -c \"$CONTA_PUBBLICATI\"" 2>/dev/null |
			awk '$1 == "pubblicati" {print $2}' | tail -1)
		if [ "$PUBBLICATI" != 0 ]; then
			echo "Sul server ci sono ${PUBBLICATI:-?} cose pubblicate sul web (o non si legge quante): togli la"
			echo "pubblicazione dal menu del progetto prima di aggiornare. Non ho cambiato niente."
			exit 1
		fi
		PRIMA=$(ssh "$SERVER" 'cat ~/atlante/codice/VERSIONE 2>/dev/null || echo senza-versione' | tr -cd 'a-z0-9-')
		COPIA="atlante-$(date '+%Y-%m-%d-%H%M%S')-$PRIMA.dump"
		# Room for the copy first: at least the size of the database free on the disk (the copy is smaller).
		# The copy is read to the end by pg_restore before it gets its name: a copy cut short (a full disk) stops
		# everything. The oldest beyond 5 go away.
		ssh "$SERVER" "set -e
			umask 077
			trap 'rm -f $COPIE_SERVER/$COPIA.parziale' EXIT
			mkdir -p $COPIE_SERVER && chmod 700 $COPIE_SERVER
			DIMENSIONE=\$($SERVIZI exec -T plane-db sh -c 'psql -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -tAc \"select pg_database_size(current_database())\"' | tr -cd 0-9)
			if [ -z \"\$DIMENSIONE\" ] || ! df -Pk $COPIE_SERVER | awk -v serve=\"\$DIMENSIONE\" 'NR == 2 {exit !(\$4 * 1024 >= serve)}'; then
				echo \"Sul disco del server non c'è posto per la copia del database (o non si legge quanto è grande): non aggiorno.\"
				exit 1
			fi
			$SERVIZI exec -T plane-db sh -c 'pg_dump -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -Fc' > $COPIE_SERVER/$COPIA.parziale
			$SERVIZI exec -T plane-db pg_restore -f /dev/null < $COPIE_SERVER/$COPIA.parziale
			mv $COPIE_SERVER/$COPIA.parziale $COPIE_SERVER/$COPIA
			ls -1t $COPIE_SERVER/atlante-*.dump | tail -n +6 | while read -r vecchia; do rm -f \"\$vecchia\"; done"
		# On the Mac too: a transfer cut short leaves nothing behind, and only the last 5 copies stay.
		trap 'rm -f "$COPIE_MAC/$COPIA.parziale"' EXIT
		(
			umask 077
			mkdir -p "$COPIE_MAC"
			rm -f "$COPIE_MAC"/*.parziale
			ssh "$SERVER" "cat $COPIE_SERVER/$COPIA" > "$COPIE_MAC/$COPIA.parziale"
		)
		SUL_SERVER=$(ssh "$SERVER" "wc -c < $COPIE_SERVER/$COPIA" | tr -d ' ')
		SUL_MAC=$(wc -c < "$COPIE_MAC/$COPIA.parziale" | tr -d ' ')
		if [ "$SUL_SERVER" != "$SUL_MAC" ] || [ "$SUL_MAC" -eq 0 ]; then
			echo "La copia sul Mac non è uguale a quella del server ($SUL_MAC e $SUL_SERVER byte): non aggiorno."
			exit 1
		fi
		mv "$COPIE_MAC/$COPIA.parziale" "$COPIE_MAC/$COPIA"
		trap - EXIT
		ls -1t "$COPIE_MAC"/atlante-*.dump | tail -n +6 | while read -r vecchia; do rm -f "$vecchia"; done
		echo "   Copia $COPIA ($SUL_MAC byte): sul server in $COPIE_SERVER, sul Mac in $COPIE_MAC."
		;;
	*)
		echo "Il database del server non è acceso: senza la copia non aggiorno. Guarda $SERVIZI ps"
		exit 1
		;;
esac

echo "1. Copio il codice salvato ($COMMIT) sul server, tenendo i segreti che ci sono già."
git archive --format=tar HEAD | ssh "$SERVER" 'set -e
	rm -rf ~/atlante/nuovo && mkdir -p ~/atlante/nuovo && tar -x -C ~/atlante/nuovo
	for f in .env api.env live.env; do
		if [ -e ~/atlante/codice/atlante/server/$f ]; then cp -p ~/atlante/codice/atlante/server/$f ~/atlante/nuovo/atlante/server/; fi
	done
	rm -rf ~/atlante/vecchio
	if [ -d ~/atlante/codice ]; then mv ~/atlante/codice ~/atlante/vecchio; fi
	mv ~/atlante/nuovo ~/atlante/codice
	echo '"$COMMIT"' > ~/atlante/codice/VERSIONE'

echo "2. Segreti del server (solo la prima volta)."
ssh "$SERVER" "sh ~/atlante/codice/atlante/server/crea-segreti.sh '$DOMINIO'"

echo "3. Costruisco e avvio Atlante (la prima volta 15-20 minuti)."
ssh "$SERVER" "$SERVIZI up -d --build --remove-orphans"
ssh "$SERVER" "$SERVIZI wait migrator" >/dev/null

echo "4. Aspetto che il server di Atlante sia pronto."
PRONTO="from plane.license.models import Instance; import sys; sys.exit(0 if Instance.objects.exists() else 1)"
tentativi=0
until ssh "$SERVER" "$SERVIZI exec -T api python manage.py shell -c '$PRONTO'" >/dev/null 2>&1; do
	tentativi=$((tentativi + 1))
	[ "$tentativi" -lt 60 ] || { echo "Atlante non risponde dopo 5 minuti: guarda $SERVIZI logs api"; exit 1; }
	sleep 5
done

echo "5. Dati del collaudo."
ESISTE="from plane.db.models import Workspace; import sys; sys.exit(0 if Workspace.objects.filter(slug='zeta3-collaudo').exists() else 1)"
if ! ssh "$SERVER" "$SERVIZI exec -T api python manage.py shell -c \"$ESISTE\"" >/dev/null 2>&1; then
	ssh "$SERVER" "$SERVIZI exec -T api python manage.py atlante_dati_collaudo --persone -" < "$CREDENZIALI" | grep -v '^{"levelname"'
elif [ -n "$NUOVO_GIRO" ]; then
	echo "   Nuovo giro: archivio lo spazio di prima e ne creo uno nuovo, con le date di oggi."
	ssh "$SERVER" "$SERVIZI exec -T api python manage.py atlante_dati_collaudo --nuovo-giro --persone -" < "$CREDENZIALI" | grep -v '^{"levelname"'
else
	echo "   Lo spazio Zeta3 Collaudo c'è già: non lo tocco (per un secondo giro: --nuovo-giro)."
fi
echo "Fatto: Atlante $COMMIT su https://$DOMINIO. Ora: sh atlante/server/controlla-server.sh $SERVER $DOMINIO"
