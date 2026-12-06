# Deploying Humwatan to a VPS

These steps set up Humwatan on a fresh Ubuntu 24.04 VPS (written for Hostinger KVM 1, but any Ubuntu server works).
It runs alongside other apps on the same server.

```
visitor ──HTTPS──▶ nginx ─┬─ /api/*, /data.js, /publications.js, ... ──▶ API (FastAPI)  127.0.0.1:8010 ──▶ SQLite
                          └─ everything else ─────────────────────────▶ site (Next.js)  127.0.0.1:3010
```

| On the server | What it is |
|---|---|
| `/srv/humwatan/app` | This repository, on the `production` branch |
| `/srv/humwatan/data/humwatan.sqlite3` | The database |
| `/srv/humwatan/backups` | Nightly database backups, 14 days kept |
| `/etc/humwatan/humwatan.env` | Settings (from `deploy/humwatan.env.example`) |
| `humwatan-api`, `humwatan-web`, `humwatan-backup.timer` | The services (from `deploy/systemd`) |

Everything runs as a `humwatan` user with no login, and each service can write only to its own folder.

The site's address is **humwatan.org**; `www.humwatan.org` redirects to it.

---

## 1. Before you start

- In Hostinger's panel, install **Ubuntu 24.04** on the VPS and note its IP address.
- At humwatan.org's DNS, add **A records** for `humwatan.org` and `www.humwatan.org` pointing to that IP (AAAA
  records too if the VPS has an IPv6 address). Wait until `ping humwatan.org` shows the VPS's IP.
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
adduser --system --group --home /srv/humwatan humwatan
mkdir -p /srv/humwatan/data /srv/humwatan/backups
chown humwatan:humwatan /srv/humwatan/data /srv/humwatan/backups
```

## 4. Get the code

```
sudo -u humwatan git clone --branch production https://github.com/EhsanMalik360/pakistani-academians-in-usa.git /srv/humwatan/app
```

If the repository is private, give the server read access first: run `sudo -u humwatan ssh-keygen -t ed25519`, add
`/srv/humwatan/.ssh/id_ed25519.pub` under the repository's **Settings → Deploy keys** (read-only), and clone
`git@github.com:EhsanMalik360/pakistani-academians-in-usa.git` instead.

## 5. Settings

```
mkdir -p /etc/humwatan
cp /srv/humwatan/app/deploy/humwatan.env.example /etc/humwatan/humwatan.env
chown root:humwatan /etc/humwatan/humwatan.env
chmod 640 /etc/humwatan/humwatan.env
```

## 6. The API and its database

```
cd /srv/humwatan/app/backend
sudo -u humwatan python3 -m venv .venv
sudo -u humwatan .venv/bin/pip install -r requirements.txt

# Load the directory into a new database (from data.js and the other files in the repository). Once only.
sudo bash /srv/humwatan/app/deploy/humwatan-cli.sh import-legacy

# Your editor account. It asks for a password (12+ characters).
sudo bash /srv/humwatan/app/deploy/humwatan-cli.sh create-user --email you@example.org --name "Your Name" --role admin
```

## 7. Build the site

```
sudo -u humwatan -H bash -c 'set -a; . /etc/humwatan/humwatan.env; set +a; cd /srv/humwatan/app/frontend && npm ci && npm run build'
```

## 8. Start the services

```
cp /srv/humwatan/app/deploy/systemd/humwatan-* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now humwatan-api humwatan-web humwatan-backup.timer

# Both should answer:
curl -s http://127.0.0.1:8010/api/meta | head -c 200; echo
curl -sI http://127.0.0.1:3010/ | head -1
```

If one doesn't, its log says why: `journalctl -u humwatan-api -n 50` (or `humwatan-web`).

## 9. nginx and HTTPS

```
cp /srv/humwatan/app/deploy/nginx/humwatan.conf /etc/nginx/sites-available/humwatan
ln -s /etc/nginx/sites-available/humwatan /etc/nginx/sites-enabled/humwatan
rm -f /etc/nginx/sites-enabled/default     # only if no other site on this server uses it
nginx -t && systemctl reload nginx

certbot --nginx -d humwatan.org -d www.humwatan.org --redirect -m you@example.org --agree-tos
```

Certbot adds HTTPS to the nginx file, sends plain `http://` to `https://`, and renews the certificate by
itself.

## 10. Check it

Open `https://humwatan.org/`. The directory, the profile panel, search, the alumni card and the widget
(`/widget.html?school=nust`) should all work, and `https://humwatan.org/no-such-page` should show the 404 page.

Then point people from the old GitHub Pages address to the new one when you're ready: the `main` branch and
its Pages site are untouched until you change them.

---

## Putting out a new version

Push to the `production` branch, then on the server:

```
sudo bash /srv/humwatan/app/deploy/update.sh
```

It backs up the database, pulls, installs, rebuilds the site, restarts both services and checks they answer.

**Database changes.** Adding a new *table* needs nothing: the API creates it on start. Adding a *column* to a
table that already exists does: SQLite needs an `ALTER TABLE ... ADD COLUMN ...` run before the update, e.g.
`sudo -u humwatan sqlite3 /srv/humwatan/data/humwatan.sqlite3 "ALTER TABLE people ADD COLUMN ..."`. Take a backup first
(below).

## Day to day

| | |
|---|---|
| Logs | `journalctl -u humwatan-api -f`, `journalctl -u humwatan-web -f`, `/var/log/nginx/humwatan.*.log` |
| Restart | `systemctl restart humwatan-api humwatan-web` |
| Status | `systemctl status humwatan-api humwatan-web humwatan-backup.timer` |
| Backup now | `systemctl start humwatan-backup` |
| Add an editor | `sudo bash /srv/humwatan/app/deploy/humwatan-cli.sh create-user --email them@example.org --role editor` |
| Rebuild search | `sudo bash /srv/humwatan/app/deploy/humwatan-cli.sh reindex` |

## Backups

Every night at 03:30 a compressed copy of the database goes to `/srv/humwatan/backups`, and copies older than 14
days are deleted. Those copies are on the same server, so they don't help if the server itself is lost: copy
them somewhere else regularly. From your own computer:

```
scp root@<VPS IP>:/srv/humwatan/backups/humwatan-*.sqlite3.gz .
```

Hostinger's VPS snapshots are a second safety net, but keep your own copies too.

**Restoring** a backup:

```
systemctl stop humwatan-api
gunzip -c /srv/humwatan/backups/humwatan-2026-12-06-033000.sqlite3.gz > /srv/humwatan/data/humwatan.sqlite3
rm -f /srv/humwatan/data/humwatan.sqlite3-wal /srv/humwatan/data/humwatan.sqlite3-shm
chown humwatan:humwatan /srv/humwatan/data/humwatan.sqlite3
systemctl start humwatan-api
```

## Sharing the server with another app

- Humwatan uses ports **8010** and **3010** on `127.0.0.1` only. If your other app uses either, change the port in
  the service file, in `humwatan.conf` and (for 8010) `HUMWATAN_API_URL`, then rebuild with `update.sh`.
- Each app gets its own nginx file in `/etc/nginx/sites-available` with its own `server_name`, and its own
  certbot certificate.
- KVM 1 has 4 GB of memory. Humwatan uses roughly 400–500 MB while running (two API workers of about 150 MB each,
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
