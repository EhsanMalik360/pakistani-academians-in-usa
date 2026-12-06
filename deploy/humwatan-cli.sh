#!/usr/bin/env bash
# Run a backend command on the server, as the humwatan user, against the live database:
#   sudo bash /srv/humwatan/app/deploy/humwatan-cli.sh create-user --email you@example.org --role admin
#   sudo bash /srv/humwatan/app/deploy/humwatan-cli.sh reindex
#   sudo bash /srv/humwatan/app/deploy/humwatan-cli.sh --help
set -euo pipefail

exec sudo -u humwatan -H bash -c '
    set -euo pipefail
    set -a; . /etc/humwatan/humwatan.env; set +a
    cd /srv/humwatan/app/backend
    exec .venv/bin/python -m app.cli "$@"
' humwatan-cli "$@"
