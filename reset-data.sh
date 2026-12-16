#!/usr/bin/env bash
# Deliberately disabled for this fresh-install release.
# A destructive reset requires a separately reviewed retention and recovery procedure.
set -Eeuo pipefail
cat >&2 <<'MSG'
ERROR: reset-data.sh is disabled in the PostgreSQL fresh-install release.
It will not stop containers, remove volumes, or delete database records.
For an approved data reset, first create and verify a PostgreSQL pg_dump backup,
obtain written business approval, and execute a separately reviewed runbook.
MSG
exit 2
