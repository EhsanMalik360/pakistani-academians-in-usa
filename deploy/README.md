# Deploying Rabta to a VPS

These steps set up Rabta on a fresh Ubuntu 24.04 VPS (written for Hostinger KVM 1, but any Ubuntu server works).
It runs alongside other apps on the same server.

```
visitor ──HTTPS──▶ nginx ─┬─ /api/*, /data.js, /publications.js, ... ──▶ API (FastAPI)  127.0.0.1:8010 ──▶ SQLite
                          └─ everything else ─────────────────────────▶ site (Next.js)  127.0.0.1:3010
```

| On the server | What it is |
|---|---|
| `/srv/rabta/app` | This repository, on the `production` branch |
| `/srv/rabta/data/rabta.sqlite3` | The database |
| `/srv/rabta/backups` | Nightly database backups, 14 days kept |
| `/etc/rabta/rabta.env` | Settings (from `deploy/rabta.env.example`) |
| `rabta-api`, `rabta-web`, `rabta-backup.timer` | The services (from `deploy/systemd`) |

Everything runs as a `rabta` user with no login, and each service can write only to its own folder.

In the commands below, replace **`rabta.example.org`** with your domain.

---

## 1. Before you start

- In Hostinger's panel, install **Ubuntu 24.04** on the VPS and note its IP address.
- At your domain's DNS, add an **A record** pointing the domain (e.g. `rabta.example.org`) to that IP. Add an
  AAAA record too if the VPS has an IPv6 address. Wait until `ping rabta.example.org` shows the VPS's IP.
- Sign in: `ssh root@<VPS IP>`.

## 2. Install the software

```
apt update && apt upgrade -y
apt install -y git nginx python3-venv sqlite3 curl ufw certbot python3-certbot-nginx

# Node.js 24 (Next.js needs 20.9 or newer)
curl -fsSL https://deb.nodesource.com/setup_24.x | bash -
apt install -y nodejs

# Firewall: SSH and web only
ufw allow OpenSSH
ufw allow 'Nginx Full'
ufw --force enable
```

If the server already runs your other app, skip whatever is already installed. `ufw` keeps any rules that app
needs, but check `ufw status` lists them.

## 3. Create the user and folders

```
adduser --system --group --home /srv/rabta rabta
mkdir -p /srv/rabta/data /srv/rabta/backups
chown rabta:rabta /srv/rabta/data /srv/rabta/backups
```

## 4. Get the code

```
sudo -u rabta git clone --branch production https://github.com/EhsanMalik360/pakistani-academians-in-usa.git /srv/rabta/app
```

If the repository is private, give the server read access first: run `sudo -u rabta ssh-keygen -t ed25519`, add
`/srv/rabta/.ssh/id_ed25519.pub` under the repository's **Settings → Deploy keys** (read-only), and clone
`git@github.com:EhsanMalik360/pakistani-academians-in-usa.git` instead.

## 5. Settings

```
mkdir -p /etc/rabta
cp /srv/rabta/app/deploy/rabta.env.example /etc/rabta/rabta.env
sed -i 's/rabta.example.org/YOUR-DOMAIN/g' /etc/rabta/rabta.env
chown root:rabta /etc/rabta/rabta.env
chmod 640 /etc/rabta/rabta.env
```

## 6. The API and its database

```
cd /srv/rabta/app/backend
sudo -u rabta python3 -m venv .venv
sudo -u rabta .venv/bin/pip install -r requirements.txt

# Load the directory into a new database (from data.js and the other files in the repository). Once only.
sudo bash /srv/rabta/app/deploy/rabta-cli.sh import-legacy

# Your editor account. It asks for a password (12+ characters).
sudo bash /srv/rabta/app/deploy/rabta-cli.sh create-user --email you@example.org --name "Your Name" --role admin
```

## 7. Build the site

```
sudo -u rabta -H bash -c 'set -a; . /etc/rabta/rabta.env; set +a; cd /srv/rabta/app/frontend && npm ci && npm run build'
```

## 8. Start the services

```
cp /srv/rabta/app/deploy/systemd/rabta-* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now rabta-api rabta-web rabta-backup.timer

# Both should answer:
curl -s http://127.0.0.1:8010/api/meta | head -c 200; echo
curl -sI http://127.0.0.1:3010/ | head -1
```

If one doesn't, its log says why: `journalctl -u rabta-api -n 50` (or `rabta-web`).

## 9. nginx and HTTPS

```
cp /srv/rabta/app/deploy/nginx/rabta.conf /etc/nginx/sites-available/rabta
sed -i 's/rabta.example.org/YOUR-DOMAIN/g' /etc/nginx/sites-available/rabta
ln -s /etc/nginx/sites-available/rabta /etc/nginx/sites-enabled/rabta
rm -f /etc/nginx/sites-enabled/default     # only if no other site on this server uses it
nginx -t && systemctl reload nginx

certbot --nginx -d YOUR-DOMAIN --redirect -m you@example.org --agree-tos
```

Certbot adds HTTPS to the nginx file, sends plain `http://` to `https://`, and renews the certificate by
itself. To serve `www.` as well, add it to `server_name` in the nginx file and add `-d www.YOUR-DOMAIN` to
the certbot command.

## 10. Check it

Open `https://YOUR-DOMAIN/`. The directory, the profile panel, search, the alumni card and the widget
(`/widget.html?school=nust`) should all work, and `https://YOUR-DOMAIN/no-such-page` should show the 404 page.

Then point people from the old GitHub Pages address to the new one when you're ready: the `main` branch and
its Pages site are untouched until you change them.

---

## Putting out a new version

Push to the `production` branch, then on the server:

```
sudo bash /srv/rabta/app/deploy/update.sh
```

It backs up the database, pulls, installs, rebuilds the site, restarts both services and checks they answer.

**Database changes.** Adding a new *table* needs nothing: the API creates it on start. Adding a *column* to a
table that already exists does: SQLite needs an `ALTER TABLE ... ADD COLUMN ...` run before the update, e.g.
`sudo -u rabta sqlite3 /srv/rabta/data/rabta.sqlite3 "ALTER TABLE people ADD COLUMN ..."`. Take a backup first
(below).

## Day to day

| | |
|---|---|
| Logs | `journalctl -u rabta-api -f`, `journalctl -u rabta-web -f`, `/var/log/nginx/rabta.*.log` |
| Restart | `systemctl restart rabta-api rabta-web` |
| Status | `systemctl status rabta-api rabta-web rabta-backup.timer` |
| Backup now | `systemctl start rabta-backup` |
| Add an editor | `sudo bash /srv/rabta/app/deploy/rabta-cli.sh create-user --email them@example.org --role editor` |
| Rebuild search | `sudo bash /srv/rabta/app/deploy/rabta-cli.sh reindex` |

## Backups

Every night at 03:30 a compressed copy of the database goes to `/srv/rabta/backups`, and copies older than 14
days are deleted. Those copies are on the same server, so they don't help if the server itself is lost: copy
them somewhere else regularly. From your own computer:

```
scp root@<VPS IP>:/srv/rabta/backups/rabta-*.sqlite3.gz .
```

Hostinger's VPS snapshots are a second safety net, but keep your own copies too.

**Restoring** a backup:

```
systemctl stop rabta-api
gunzip -c /srv/rabta/backups/rabta-2026-12-06-033000.sqlite3.gz > /srv/rabta/data/rabta.sqlite3
rm -f /srv/rabta/data/rabta.sqlite3-wal /srv/rabta/data/rabta.sqlite3-shm
chown rabta:rabta /srv/rabta/data/rabta.sqlite3
systemctl start rabta-api
```

## Sharing the server with another app

- Rabta uses ports **8010** and **3010** on `127.0.0.1` only. If your other app uses either, change the port in
  the service file, in `rabta.conf` and (for 8010) `RABTA_API_URL`, then rebuild with `update.sh`.
- Each app gets its own nginx file in `/etc/nginx/sites-available` with its own `server_name`, and its own
  certbot certificate.
- KVM 1 has 4 GB of memory. Rabta uses roughly 400–500 MB while running (two API workers of about 150 MB each,
  plus Next.js), and more, often 1–2 GB, for the minute `update.sh` takes to build the site. Add a swap file
  so a build can never run the server out of memory:

  ```
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
  ```

## Cloudflare (optional)

If you later put the domain behind Cloudflare's proxy (orange cloud), nginx sees Cloudflare's addresses instead
of visitors', so the sign-in and suggestion limits would count all visitors as one. Tell nginx to trust
Cloudflare's header: add `set_real_ip_from` lines for [Cloudflare's IP ranges](https://www.cloudflare.com/ips/)
and `real_ip_header CF-Connecting-IP;` to the `server` block, and set SSL mode to **Full (strict)** in Cloudflare.
