# The one Caddy image (AD-12): compose and the playtest (Railway) run the same Caddy.
# Built from the repo root:
#   docker build -f infra/Dockerfile .
# CADDY_MODE (local | playtest) picks the mode; infra/entrypoint.sh checks it first.
FROM caddy:2.11.9

COPY infra/Caddyfile /etc/caddy/Caddyfile
COPY infra/modes /etc/caddy/modes
COPY infra/entrypoint.sh /usr/local/bin/caddy-entrypoint.sh

# The base image's CMD would be passed to the guard as arguments; it starts Caddy itself.
ENTRYPOINT ["/bin/sh", "/usr/local/bin/caddy-entrypoint.sh"]
CMD []
