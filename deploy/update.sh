#!/usr/bin/env bash
# Put the latest code from GitHub live: back up the database, pull, rebuild, restart, check.
#
#   sudo bash /srv/humwatan/app/deploy/update.sh              # the production branch
#   sudo bash /srv/humwatan/app/deploy/update.sh some-branch  # another branch
#
# The site stays up while it builds (about a minute), then restarts in a few seconds. Pages opened during
# the build can occasionally fail to load a file; a reload fixes it.
set -euo pipefail

APP=/srv/humwatan/app
ENV_FILE=/etc/humwatan/humwatan.env

# Run a command as the humwatan user, in the app folder, with the server's settings loaded.
as_humwatan() {
    sudo -u humwatan -H bash -c "set -euo pipefail; set -a; . '$ENV_FILE'; set +a; cd '$APP'; $1"
}

main() {
    local branch="${1:-production}"
    [[ $EUID -eq 0 ]] || { echo "Run it with sudo." >&2; exit 1; }

    echo "== Backing up the database"
    sudo -u humwatan bash "$APP/deploy/backup.sh"

    echo "== Getting the latest $branch"
    as_humwatan "git fetch --quiet origin && git checkout --quiet '$branch' && git pull --ff-only --quiet origin '$branch'"
    as_humwatan "git log --oneline -1"

    echo "== Updating the API"
    as_humwatan "cd backend && .venv/bin/pip install --quiet --disable-pip-version-check -r requirements.txt"

    echo "== Building the site"
    as_humwatan "cd frontend && npm ci --no-audit --no-fund --loglevel=error && npm run build"

    echo "== Restarting"
    systemctl restart humwatan-api humwatan-web

    for _ in $(seq 1 30); do
        if curl -fsS -o /dev/null http://127.0.0.1:8010/api/meta && curl -fsS -o /dev/null http://127.0.0.1:3010/; then
            echo "== Live"
            return 0
        fi
        sleep 1
    done
    echo "Not answering after 30 s. See: sudo journalctl -u humwatan-api -u humwatan-web -n 50" >&2
    exit 1
}

# Everything is inside main, so bash has read the whole script before `git pull` can change this file.
main "$@"
