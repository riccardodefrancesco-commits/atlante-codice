#!/bin/sh
# Copyright (c) 2026 Zeta3. Parte di Atlante, copia modificata di Plane.
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.
#
# Two checks of the test server from the internet (zeta3-progetti, docs/regole/sicurezza.md, level 2, points 5
# and 12; decision of 4 November 2026). Point 11 of controlla-server.sh, and also by itself:
#
#   sh atlante/server/controlla-accessi.sh atlante-collaudo collaudo.zeta3.it
#
# - The limit of the sign-ins counts the true address: 15 wrong sign-ins, each with a different made-up
#   X-Forwarded-For, are stopped all the same from the eleventh (Django with NUM_PROXIES=1 behind Caddy).
# - A file of the storage opened without the signed link that Atlante writes is an error.
# It changes no data: the sign-ins are for emails that do not exist. For a minute after it, sign-ins from this
# Mac are stopped too: that is the limit working. It never prints a secret. It exits with 1 if a point is not
# in order.

set -u
cd "$(git rev-parse --show-toplevel)"

SERVER=${1:?"Indica l'accesso, per esempio atlante-collaudo"}
DOMINIO=${2:?"Indica il dominio, per esempio collaudo.zeta3.it"}
SITO="https://$DOMINIO"
CARTELLA="cd ~/atlante/codice/atlante/server"
SERVIZI="$CARTELLA && docker compose -f docker-compose.collaudo.yml"
PROBLEMI=0

ok() { printf 'OK  %s\n' "$1"; }
no() { printf 'NO  %s\n' "$1"; PROBLEMI=$((PROBLEMI + 1)); }
da_vedere() { printf '??  %s\n' "$1"; }
dentro() { ssh -o BatchMode=yes "$SERVER" "$@" 2>/dev/null; }

echo "11. Limite degli accessi e file privati"

[ "$(dentro "$CARTELLA && grep -c '^NUM_PROXIES=1\$' api.env")" = 1 ] \
	&& ok "Django conta un solo passaggio davanti, il proxy (NUM_PROXIES=1)" || no "NUM_PROXIES=1 manca nei segreti del server"

# The form of the sign-in, as a browser sends it: the cookie and the code of the form first.
BISCOTTI=$(mktemp)
FERMATI=0
PRIMO=""
for N in $(seq 1 15); do
	CODICE=$(curl -s -b "$BISCOTTI" -c "$BISCOTTI" --max-time 15 "$SITO/auth/get-csrf-token/" |
		python3 -c 'import json, sys; print(json.load(sys.stdin).get("csrf_token", ""))' 2>/dev/null)
	DOVE=$(curl -s -o /dev/null -w '%{redirect_url}' -b "$BISCOTTI" -c "$BISCOTTI" --max-time 15 \
		-H "X-Forwarded-For: 198.51.100.$N" -H "Origin: $SITO" -H "Referer: $SITO/" \
		--data-urlencode "csrfmiddlewaretoken=$CODICE" --data-urlencode "email=nessuno-$N@esempio.it" \
		--data-urlencode "password=sbagliata-$N" "$SITO/auth/sign-in/")
	case "$DOVE" in *RATE_LIMIT_EXCEEDED*) FERMATI=$((FERMATI + 1)) ;; esac
	[ -n "$PRIMO" ] || PRIMO=$DOVE
done
rm -f "$BISCOTTI"
case "$PRIMO" in
	*RATE_LIMIT_EXCEEDED*) da_vedere "il limite era già scattato prima della prova: riprova tra un minuto" ;;
	"") no "la pagina di accesso non risponde come un browser se l'aspetta" ;;
	*)
		[ "$FERMATI" -ge 5 ] && ok "15 accessi sbagliati con 15 indirizzi finti: fermati dall'undicesimo ($FERMATI su 15)" \
			|| no "15 accessi sbagliati con indirizzi finti: fermati solo $FERMATI (il limite si aggira)"
		;;
esac

# A file that is there, if the server has one; otherwise a made-up name: without the signed link both are an error.
CHIAVE=$(dentro "$SERVIZI exec -T api python manage.py shell -c \"from plane.db.models import FileAsset; print(FileAsset.objects.exclude(asset='').values_list('asset', flat=True).first() or '')\"" |
	grep -v '^{' | tail -1)
QUALE="un file vero"
if [ -z "$CHIAVE" ]; then
	CHIAVE="prova-accessi/inventato-$(date +%s).png"
	QUALE="un nome inventato: sul server non ci sono file"
fi
ARCHIVIO=$(dentro "$CARTELLA && sed -n 's/^BUCKET_NAME=//p' .env")
INDIRIZZO=$(python3 -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$CHIAVE")
RISPOSTA=$(curl -s -o /dev/null -w '%{http_code}' --max-time 15 "$SITO/${ARCHIVIO:-uploads}/$INDIRIZZO")
[ "$RISPOSTA" = 403 ] && ok "un file aperto senza il link firmato dà errore ($RISPOSTA, con $QUALE)" \
	|| no "un file aperto senza il link firmato risponde $RISPOSTA ($QUALE)"

[ "$PROBLEMI" -eq 0 ] || exit 1
