#!/usr/bin/env bash
# Run a backend command on the server, as the rabta user, against the live database:
#   sudo bash /srv/rabta/app/deploy/rabta-cli.sh create-user --email you@example.org --role admin
#   sudo bash /srv/rabta/app/deploy/rabta-cli.sh reindex
#   sudo bash /srv/rabta/app/deploy/rabta-cli.sh --help
set -euo pipefail

exec sudo -u rabta -H bash -c '
    set -euo pipefail
    set -a; . /etc/rabta/rabta.env; set +a
    cd /srv/rabta/app/backend
    exec .venv/bin/python -m app.cli "$@"
' rabta-cli "$@"
