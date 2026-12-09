#!/bin/sh
# Checks Caddy's playtest mode against the running compose stack (Story 1.9, AD-12, AD-10).
# CI's compose-smoke job runs one group per step; locally, after
# `docker compose up -d --build --wait`:
#   sh infra/check-playtest-mode.sh guard
#   sh infra/check-playtest-mode.sh start
#   sh infra/check-playtest-mode.sh origin
#   sh infra/check-playtest-mode.sh paths
#   sh infra/check-playtest-mode.sh client-ip
#   sh infra/check-playtest-mode.sh secret-strip
#   sh infra/check-playtest-mode.sh down      # needs the backend stopped first
#   sh infra/check-playtest-mode.sh stop
# It runs the compose-built Caddy image a second time, in playtest mode, on the compose
# network next to the local Caddy, with BACKEND_UPSTREAM=backend:8000.
set -eu

IMAGE="${CADDY_IMAGE:-lifemode-caddy}"
NETWORK="${COMPOSE_NETWORK:-lifemode_default}"
NAME=lifemode-caddy-playtest-check
PORT="${PLAYTEST_CHECK_PORT:-8081}"
BASE="http://127.0.0.1:$PORT"
# A test value, not a secret: at least 32 bytes and not the placeholder.
SECRET=ci-origin-secret-not-used-anywhere-else-0123
PLACEHOLDER=change-me-placeholder-not-a-real-secret-0000
FORGED=198.51.100.77
VISITOR=203.0.113.9

fail() {
	echo "FAIL: $1" >&2
	exit 1
}

# `guard` gives up on a Caddy that starts: GNU `timeout` on Linux, coreutils' `gtimeout`
# on macOS (`brew install coreutils`), which has neither by default (#234). CI's
# compose-smoke runs `guard` both with `timeout` and with only `gtimeout` (#330). The
# gtimeout run's PATH holds only sh, docker, grep, sed, curl and sleep, so a new tool in
# the guard path must be added to that shim list in ci.yml too.
TIMEOUT=""
if command -v timeout >/dev/null 2>&1; then
	TIMEOUT=timeout
elif command -v gtimeout >/dev/null 2>&1; then
	TIMEOUT=gtimeout
fi

# The guard must exit 1 with one line naming the variable and never print the secret.
refused() {
	label="$1" variable="$2"
	shift 2
	set +e
	# A guard that lets Caddy start would never return: give up after 60 s.
	out="$("$TIMEOUT" 60 docker run --rm --name "$NAME-guard" -e BACKEND_UPSTREAM=backend:8000 		"$@" "$IMAGE" 2>&1)"
	code=$?
	set -e
	if [ "$code" = 124 ]; then
		docker rm -f "$NAME-guard" >/dev/null 2>&1 || true
		fail "$label: timed out, so Caddy started"
	fi
	[ "$code" = 1 ] || fail "$label: exit $code, expected 1"
	echo "$out" | grep -q "$variable" || fail "$label: the refusal doesn't name $variable"
	case "$out" in *"$SECRET"* | *"$PLACEHOLDER"* | *"0123456789012345678901234567890"*)
		fail "$label: the refusal prints the value" ;;
	esac
	echo "ok: $label refused"
}

# status, then the response headers, of one request; the body goes to /tmp/playtest-body.
request() {
	curl -sS -D /tmp/playtest-headers -o /tmp/playtest-body -w '%{http_code}' "$@"
}

expect_refusal() {
	label="$1"
	shift
	status="$(request "$@")"
	[ "$status" = 403 ] || fail "$label: $status, expected 403"
	grep -qi '^content-type: application/json' /tmp/playtest-headers || fail "$label: content-type"
	grep -qi '^cache-control: no-store' /tmp/playtest-headers || fail "$label: cache-control"
	grep -q '"code":"origin_refused"' /tmp/playtest-body || fail "$label: code"
	grep -q '"state":null' /tmp/playtest-body || fail "$label: state"
	echo "ok: $label -> 403 origin_refused"
}

# Railway's healthcheck path (.railway/railway.ts): an empty 200 from Caddy, no secret.
expect_health() {
	label="$1"
	status="$(request "$BASE/caddy-health")"
	[ "$status" = 200 ] || fail "$label: /caddy-health $status, expected 200"
	[ ! -s /tmp/playtest-body ] || fail "$label: /caddy-health has a body"
	grep -qi '^cache-control: no-store' /tmp/playtest-headers || fail "$label: /caddy-health cache-control"
	echo "ok: $label -> /caddy-health 200"
}

case "${1:-}" in
guard)
	[ -n "$TIMEOUT" ] || fail "guard needs timeout (Linux/CI) or coreutils' gtimeout (macOS: brew install coreutils)"
	ok_proxy="-e TRUSTED_PROXIES=10.0.0.0/8 -e CLIENT_IP_HEADERS=X-Forwarded-For"
	# shellcheck disable=SC2086
	refused "short secret (31 bytes)" ORIGIN_SECRET -e CADDY_MODE=playtest $ok_proxy \
		-e ORIGIN_SECRET=0123456789012345678901234567890
	# shellcheck disable=SC2086
	refused "placeholder secret" ORIGIN_SECRET -e CADDY_MODE=playtest $ok_proxy \
		-e "ORIGIN_SECRET=$PLACEHOLDER"
	# shellcheck disable=SC2086
	refused "no secret" ORIGIN_SECRET -e CADDY_MODE=playtest $ok_proxy
	refused "no TRUSTED_PROXIES" TRUSTED_PROXIES -e CADDY_MODE=playtest \
		-e CLIENT_IP_HEADERS=X-Forwarded-For -e "ORIGIN_SECRET=$SECRET"
	refused "no CLIENT_IP_HEADERS" CLIENT_IP_HEADERS -e CADDY_MODE=playtest \
		-e TRUSTED_PROXIES=10.0.0.0/8 -e "ORIGIN_SECRET=$SECRET"
	# shellcheck disable=SC2086
	refused "secret with a trailing space" ORIGIN_SECRET -e CADDY_MODE=playtest $ok_proxy \
		-e "ORIGIN_SECRET=$SECRET "
	refused "whitespace-only TRUSTED_PROXIES" TRUSTED_PROXIES -e CADDY_MODE=playtest \
		-e "TRUSTED_PROXIES=  " -e CLIENT_IP_HEADERS=X-Forwarded-For -e "ORIGIN_SECRET=$SECRET"
	refused "whitespace-only CLIENT_IP_HEADERS" CLIENT_IP_HEADERS -e CADDY_MODE=playtest \
		-e TRUSTED_PROXIES=10.0.0.0/8 -e "CLIENT_IP_HEADERS=  " -e "ORIGIN_SECRET=$SECRET"
	refused "unknown mode" CADDY_MODE -e CADDY_MODE=staging -e "ORIGIN_SECRET=$SECRET"
	# The backend's PORT and the port in Caddy's BACKEND_UPSTREAM, both in
	# .railway/railway.ts, must be the same, or every /api request gets Caddy's 503.
	backend_port="$(sed -n '/service("backend"/,/^  });/s/^ *PORT: "\([0-9]*\)",.*$/\1/p' .railway/railway.ts)"
	upstream_port="$(sed -n 's/^ *BACKEND_UPSTREAM: "[^"]*:\([0-9]*\)",.*$/\1/p' .railway/railway.ts)"
	[ -n "$backend_port" ] || fail "no backend PORT literal in .railway/railway.ts"
	[ -n "$upstream_port" ] || fail "no BACKEND_UPSTREAM literal with a port in .railway/railway.ts"
	[ "$backend_port" = "$upstream_port" ] ||
		fail "backend PORT $backend_port, but BACKEND_UPSTREAM names port $upstream_port"
	echo "ok: the backend's PORT ($backend_port) is the port in BACKEND_UPSTREAM"
	# The production TRUSTED_PROXIES, read from .railway/railway.ts, must parse in Caddy.
	prod_proxies="$(sed -n 's/^ *TRUSTED_PROXIES: "\(.*\)",.*$/\1/p' .railway/railway.ts)"
	[ -n "$prod_proxies" ] || fail "no TRUSTED_PROXIES literal in .railway/railway.ts"
	docker run --rm --entrypoint caddy -e CADDY_MODE=playtest \
		-e "TRUSTED_PROXIES=$prod_proxies" -e CLIENT_IP_HEADERS=X-Forwarded-For \
		-e "ORIGIN_SECRET=$SECRET" -e BACKEND_UPSTREAM=backend:8000 \
		"$IMAGE" validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 ||
		fail "Caddy rejects the production TRUSTED_PROXIES ($prod_proxies)"
	echo "ok: the production TRUSTED_PROXIES ($prod_proxies) parses"
	# Past the guard (caddy run directly) with no ORIGIN_SECRET: a request without the
	# header must still be refused, not match the empty secret.
	docker rm -f "$NAME-bare" >/dev/null 2>&1 || true
	docker run -d --name "$NAME-bare" -p "127.0.0.1:$((PORT + 2)):8080" --entrypoint caddy 		-e CADDY_MODE=playtest -e TRUSTED_PROXIES=10.0.0.0/8 -e CLIENT_IP_HEADERS=X-Forwarded-For 		"$IMAGE" run --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null
	tries=0
	until curl -s -o /dev/null "http://127.0.0.1:$((PORT + 2))/"; do
		tries=$((tries + 1))
		[ "$tries" -lt 30 ] || { docker rm -f "$NAME-bare" >/dev/null; fail "bare Caddy didn't answer"; }
		sleep 1
	done
	status="$(curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:$((PORT + 2))/api/health")"
	docker rm -f "$NAME-bare" >/dev/null
	[ "$status" = 403 ] || fail "empty ORIGIN_SECRET, no header: $status, expected 403"
	echo "ok: empty ORIGIN_SECRET refuses a request without the header"
	;;
start)
	# Trust the compose network: the peer of a request from the host is its gateway.
	subnets="$(docker network inspect "$NETWORK" -f '{{range .IPAM.Config}}{{.Subnet}} {{end}}')"
	[ -n "$subnets" ] || fail "no subnet for $NETWORK"
	docker rm -f "$NAME" >/dev/null 2>&1 || true
	docker run -d --name "$NAME" --network "$NETWORK" -p "127.0.0.1:$PORT:8080" \
		-e CADDY_MODE=playtest -e "ORIGIN_SECRET=$SECRET" \
		-e "TRUSTED_PROXIES=$subnets" -e CLIENT_IP_HEADERS=X-Forwarded-For \
		-e BACKEND_UPSTREAM=backend:8000 "$IMAGE" >/dev/null
	tries=0
	until [ "$(curl -s -o /dev/null -w '%{http_code}' -H "x-origin-secret: $SECRET" \
		"$BASE/api/health" || true)" = 200 ]; do
		tries=$((tries + 1))
		[ "$tries" -lt 30 ] || { docker logs "$NAME" >&2; fail "playtest Caddy didn't answer"; }
		sleep 1
	done
	echo "ok: playtest Caddy up, trusting $subnets"
	;;
origin)
	expect_refusal "no secret, /api/health" "$BASE/api/health"
	expect_refusal "wrong secret, /api/health" -H "x-origin-secret: ${SECRET}x" "$BASE/api/health"
	expect_refusal "no secret, /" "$BASE/"
	expect_refusal "no secret, /openapi.json" "$BASE/openapi.json"
	expect_refusal "no secret, below /caddy-health" "$BASE/caddy-health/x"
	expect_health "no secret"
	status="$(request -H "x-origin-secret: $SECRET" "$BASE/api/health")"
	[ "$status" = 200 ] || fail "right secret: $status, expected 200"
	grep -q '"status":"ok"' /tmp/playtest-body || fail "right secret: health body"
	echo "ok: right secret -> 200"
	;;
paths)
	status="$(request -H "x-origin-secret: $SECRET" "$BASE/openapi.json")"
	[ "$status" = 200 ] || fail "/openapi.json: $status, expected 200"
	for path in / /docs /hjem /api-x; do
		status="$(request -H "x-origin-secret: $SECRET" "$BASE$path")"
		[ "$status" = 404 ] || fail "$path: $status, expected 404"
	done
	echo "ok: /openapi.json served, non-API paths 404"
	;;
client-ip)
	# The backend keys sign-up attempts by X-Client-IP's network (AD-10). Caddy must set
	# it from the trusted X-Forwarded-For, not pass on the visitor's own X-Client-IP.
	# An invalid nickname, so no user is made; the attempt is counted.
	psql() { docker compose exec -T db psql -U lifemode -d lifemode -tAc "$1"; }
	keys="$(docker compose exec -T backend python -c "
from app.settings import get_settings
from app.shared.api.auth import hmac_key
s = get_settings()
print(hmac_key(s, 'net:$VISITOR'), hmac_key(s, 'net:$FORGED'))
")"
	# shellcheck disable=SC2086
	set -- $keys
	visitor_before="$(psql "SELECT count(*) FROM auth_attempts WHERE network_key = '$1'")"
	forged_before="$(psql "SELECT count(*) FROM auth_attempts WHERE network_key = '$2'")"
	status="$(request -X POST "$BASE/api/account" \
		-H "x-origin-secret: $SECRET" -H 'Content-Type: application/json' \
		-H "X-Client-IP: $FORGED" -H "X-Forwarded-For: $VISITOR" \
		-d '{"email":"caddy.playtest@eksempel.no","password":"riktig hest batteri","nickname":"a","stay_logged_in":false}')"
	# 422 for the nickname, or 429 if the hour's limit for this network is used up.
	case "$status" in 422 | 429) ;; *) fail "sign-up: unexpected $status" ;; esac
	[ "$(psql "SELECT count(*) FROM auth_attempts WHERE network_key = '$1'")" = "$((visitor_before + 1))" ] ||
		fail "the attempt isn't keyed by the X-Forwarded-For address"
	[ "$(psql "SELECT count(*) FROM auth_attempts WHERE network_key = '$2'")" = "$forged_before" ] ||
		fail "the forged X-Client-IP reached the backend"
	echo "ok: X-Client-IP is {client_ip} from the trusted header"
	;;
secret-strip)
	# The origin secret stops at Caddy (AD-12): a stub upstream echoes the headers it gets.
	docker rm -f "$NAME-echo" "$NAME-strip" >/dev/null 2>&1 || true
	docker run -d --name "$NAME-echo" --network "$NETWORK" --entrypoint sh "$IMAGE" -c \
		'printf "{\n\tadmin off\n}\n:9000 {\n\trespond \"secret=[{http.request.header.X-Origin-Secret}] ip=[{http.request.header.X-Client-IP}]\"\n}\n" > /tmp/echo.caddy && exec caddy run --config /tmp/echo.caddy --adapter caddyfile' \
		>/dev/null
	subnets="$(docker network inspect "$NETWORK" -f '{{range .IPAM.Config}}{{.Subnet}} {{end}}')"
	docker run -d --name "$NAME-strip" --network "$NETWORK" -p "127.0.0.1:$((PORT + 1)):8080" \
		-e CADDY_MODE=playtest -e "ORIGIN_SECRET=$SECRET" \
		-e "TRUSTED_PROXIES=$subnets" -e CLIENT_IP_HEADERS=X-Forwarded-For \
		-e "BACKEND_UPSTREAM=$NAME-echo:9000" "$IMAGE" >/dev/null
	tries=0
	until [ "$(curl -s -o /tmp/playtest-body -w '%{http_code}' -H "x-origin-secret: $SECRET" \
		-H "X-Forwarded-For: $VISITOR" "http://127.0.0.1:$((PORT + 1))/api/echo" || true)" = 200 ]; do
		tries=$((tries + 1))
		[ "$tries" -lt 30 ] || {
			docker logs "$NAME-strip" >&2
			docker rm -f "$NAME-echo" "$NAME-strip" >/dev/null
			fail "the secret-strip pair didn't answer"
		}
		sleep 1
	done
	docker rm -f "$NAME-echo" "$NAME-strip" >/dev/null
	grep -q 'secret=\[\]' /tmp/playtest-body || fail "x-origin-secret reached the upstream"
	grep -q "ip=\[$VISITOR\]" /tmp/playtest-body || fail "the upstream got no X-Client-IP"
	echo "ok: the origin secret stops at Caddy"
	;;
down)
	status="$(request -H "x-origin-secret: $SECRET" "$BASE/api/health")"
	[ "$status" = 503 ] || fail "backend down: $status, expected 503"
	grep -qi '^content-type: application/json' /tmp/playtest-headers || fail "503: content-type"
	grep -q '"code":"unavailable"' /tmp/playtest-body || fail "503: code"
	grep -q '"state":null' /tmp/playtest-body || fail "503: state"
	echo "ok: backend down -> 503 unavailable"
	expect_refusal "backend down, no secret" "$BASE/api/health"
	expect_health "backend down"
	;;
stop)
	docker logs "$NAME" 2>&1 | tail -20 || true
	docker rm -f "$NAME" "$NAME-echo" "$NAME-strip" "$NAME-bare" >/dev/null 2>&1 || true
	;;
*)
	echo "usage: $0 guard|start|origin|paths|client-ip|secret-strip|down|stop" >&2
	exit 2
	;;
esac
