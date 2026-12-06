#!/usr/bin/env bash
# Put the latest code from GitHub live: back up the database, pull, rebuild, restart, check.
#
#   sudo bash /srv/rabta/app/deploy/update.sh              # the production branch
#   sudo bash /srv/rabta/app/deploy/update.sh some-branch  # another branch
#
# The site stays up while it builds (about a minute), then restarts in a few seconds. Pages opened during
# the build can occasionally fail to load a file; a reload fixes it.
set -euo pipefail

APP=/srv/rabta/app
ENV_FILE=/etc/rabta/rabta.env

# Run a command as the rabta user, in the app folder, with the server's settings loaded.
as_rabta() {
    sudo -u rabta -H bash -c "set -euo pipefail; set -a; . '$ENV_FILE'; set +a; cd '$APP'; $1"
}

main() {
    local branch="${1:-production}"
    [[ $EUID -eq 0 ]] || { echo "Run it with sudo." >&2; exit 1; }

    echo "== Backing up the database"
    sudo -u rabta bash "$APP/deploy/backup.sh"

    echo "== Getting the latest $branch"
    as_rabta "git fetch --quiet origin && git checkout --quiet '$branch' && git pull --ff-only --quiet origin '$branch'"
    as_rabta "git log --oneline -1"

    echo "== Updating the API"
    as_rabta "cd backend && .venv/bin/pip install --quiet --disable-pip-version-check -r requirements.txt"

    echo "== Building the site"
    as_rabta "cd frontend && npm ci --no-audit --no-fund --loglevel=error && npm run build"

    echo "== Restarting"
    systemctl restart rabta-api rabta-web

    for _ in $(seq 1 30); do
        if curl -fsS -o /dev/null http://127.0.0.1:8010/api/meta && curl -fsS -o /dev/null http://127.0.0.1:3010/; then
            echo "== Live"
            return 0
        fi
        sleep 1
    done
    echo "Not answering after 30 s. See: sudo journalctl -u rabta-api -u rabta-web -n 50" >&2
    exit 1
}

# Everything is inside main, so bash has read the whole script before `git pull` can change this file.
main "$@"
