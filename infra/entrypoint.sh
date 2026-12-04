#!/bin/sh
# Caddy's entrypoint guard (AD-12): checks CADDY_MODE before Caddy starts.
#   local (default)  today's local behaviour; nothing to check.
#   playtest         refuses to start unless TRUSTED_PROXIES and CLIENT_IP_HEADERS are set
#                    and ORIGIN_SECRET is at least 32 bytes and not the .env.example
#                    placeholder.
# Any other mode is refused. A refusal prints one line naming the variable, never its value.
set -eu

PLACEHOLDER="change-me-placeholder-not-a-real-secret-0000"

refuse() {
	echo "caddy entrypoint: $1; not starting." >&2
	exit 1
}

mode="${CADDY_MODE:-local}"
case "$mode" in
local) ;;
playtest)
	[ -n "${TRUSTED_PROXIES:-}" ] || refuse "TRUSTED_PROXIES is not set (CADDY_MODE=playtest)"
	[ -n "${CLIENT_IP_HEADERS:-}" ] || refuse "CLIENT_IP_HEADERS is not set (CADDY_MODE=playtest)"
	secret="${ORIGIN_SECRET:-}"
	[ "$secret" != "$PLACEHOLDER" ] || refuse "ORIGIN_SECRET is the .env.example placeholder"
	# Bytes, not characters.
	[ "$(printf '%s' "$secret" | wc -c)" -ge 32 ] || refuse "ORIGIN_SECRET is shorter than 32 bytes"
	;;
*)
	refuse "CADDY_MODE must be local or playtest"
	;;
esac

# The Caddyfile imports modes/$CADDY_MODE*.caddy, so the default must be explicit.
export CADDY_MODE="$mode"
exec caddy run --config /etc/caddy/Caddyfile --adapter caddyfile
