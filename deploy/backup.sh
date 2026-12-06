#!/usr/bin/env bash
# Write a consistent, compressed copy of the database (safe while the site runs) and delete old ones.
# Runs every night through humwatan-backup.timer, and before every update. Run by hand with:
#   sudo systemctl start humwatan-backup
#
# The copies stay on this server. Also copy them somewhere else now and then: see deploy/README.md.
set -euo pipefail

set -a
. /etc/humwatan/humwatan.env
set +a

DEST="${HUMWATAN_BACKUP_DIR:-/srv/humwatan/backups}"
KEEP_DAYS="${HUMWATAN_BACKUP_DAYS:-14}"

out="$DEST/humwatan-$(date +%F-%H%M%S).sqlite3"
cd /srv/humwatan/app/backend
.venv/bin/python -m app.cli backup "$out"
gzip -f "$out"
find "$DEST" -name 'humwatan-*.sqlite3.gz' -mtime +"$KEEP_DAYS" -delete
echo "Saved $out.gz"
