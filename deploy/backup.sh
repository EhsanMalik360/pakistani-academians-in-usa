#!/usr/bin/env bash
# Write a consistent, compressed copy of the database (safe while the site runs) and delete old ones.
# Runs every night through rabta-backup.timer, and before every update. Run by hand with:
#   sudo systemctl start rabta-backup
#
# The copies stay on this server. Also copy them somewhere else now and then: see deploy/README.md.
set -euo pipefail

set -a
. /etc/rabta/rabta.env
set +a

DEST="${RABTA_BACKUP_DIR:-/srv/rabta/backups}"
KEEP_DAYS="${RABTA_BACKUP_DAYS:-14}"

out="$DEST/rabta-$(date +%F-%H%M%S).sqlite3"
cd /srv/rabta/app/backend
.venv/bin/python -m app.cli backup "$out"
gzip -f "$out"
find "$DEST" -name 'rabta-*.sqlite3.gz' -mtime +"$KEEP_DAYS" -delete
echo "Saved $out.gz"
