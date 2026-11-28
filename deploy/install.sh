#!/usr/bin/env bash
# Idempotently insert the rebalance + rebalance-db services into the host compose
# file, with a timestamped backup. Run with sudo (the compose file is root-owned).
set -euo pipefail
COMPOSE="${1:-/home/marv/apps/docker-compose.yml}"
BLOCK="$(dirname "$0")/host-compose-block.yml"
MARKER="  rebalance-db:"

if [[ ! -f "$COMPOSE" ]]; then
  echo "compose file not found: $COMPOSE" >&2
  exit 1
fi


# Patch an already-inserted static port mapping to the env-driven form
# (swapdock injects REBALANCE_PORT=<back port> at deploy; chats pattern).
if grep -q '"127.0.0.1:8011:8200"' "$COMPOSE"; then
  sed -i 's|"127.0.0.1:8011:8200"|"127.0.0.1:${REBALANCE_PORT:-9014}:8200"|' "$COMPOSE"
  echo "patched ports line to \${REBALANCE_PORT:-9014}"
fi


# Insert a healthcheck into the rebalance service if it lacks one.
# swapdock's gate runs `docker inspect {{.State.Health.Status}}` - a container
# without a healthcheck makes that template fail, which reads as
# "not found, not running". Mirror the chats pattern.
if ! grep -A6 "^  rebalance:" "$COMPOSE" | grep -q "healthcheck:"; then
  python3 - "$COMPOSE" << 'PYEOF'
import sys
p = sys.argv[1]
s = open(p).read()
hc = """    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8200/api/health', timeout=3)"]
      interval: 5s
      timeout: 5s
      start_period: 10s
"""
anchor = "    container_name: rebalance\n"
i = s.find("  rebalance:\n")
if i >= 0 and "healthcheck" not in s[i:i+900]:
    j = s.index(anchor, i) + len(anchor)
    s = s[:j] + hc + s[j:]
    open(p, "w").write(s)
    print("healthcheck inserted into rebalance service")
else:
    print("healthcheck already present")
PYEOF
fi

if grep -q "^${MARKER}$" "$COMPOSE"; then
  echo "rebalance services already present in $COMPOSE - nothing to do"
  exit 0
fi

backup="${COMPOSE}.bak-rebalance-$(date +%Y%m%dT%H%M%SZ)"
cp "$COMPOSE" "$backup"

# Insert after the last top-level service block: append at end of the services:
# section is fragile; instead append both services at the END of the file,
# which is valid as long as nothing follows the services map. The host file
# ends inside `services:` (no top-level volumes), verified 2026-11-28.
{
  cat "$COMPOSE"
  echo ""
  cat "$BLOCK"
} > "${backup}.tmp"
mv "${backup}.tmp" "$COMPOSE"

if command -v docker >/dev/null; then
  docker compose -f "$COMPOSE" config --quiet && echo "compose syntax OK (backup: $backup)"
else
  echo "inserted (backup: $backup)"
fi
