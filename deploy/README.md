# Deploying Humwatan: Cloud Run + Supabase

```
visitor ──HTTPS──▶ Cloud Run: humwatan-web (Next.js) ── /api/*, /data.js, ... ──▶ Cloud Run: humwatan-api (FastAPI)
   humwatan.org                                                                          │
                                                                                         ▼
                                                                       Supabase Postgres, schema "humwatan"
```

| Piece | Where | What |
|---|---|---|
| The site | Cloud Run service `humwatan-web`, `us-east4` | `frontend/Dockerfile`. Passes data requests to the API. |
| The API | Cloud Run service `humwatan-api`, `us-east4` | `backend/Dockerfile`. The only thing that talks to the database. |
| The database | Supabase project in **East US (North Virginia)** | Tables in the `humwatan` schema, not `public`, so Supabase's Data API never serves them. |
| The database password | Secret Manager: `humwatan-database-url` | Given to the API only. |
| Deploys | `deploy/cloudbuild.yaml` | Builds and deploys both services on every push to `production`. |

Both regions are in Northern Virginia, so each database query takes about a millisecond more than a local one.

Below, replace `<project-id>` with your Google Cloud project's ID. Commands are for the
[gcloud CLI](https://cloud.google.com/sdk/docs/install), signed in with `gcloud auth login`.

---

## 1. Supabase

1. Create a project at [supabase.com](https://supabase.com): region **East US (North Virginia)**, a strong
   database password. Use the **Pro** plan for the live site: free projects pause after a week without much
   activity and keep fewer backups.
2. **Connect** (top of the dashboard) → **Session pooler** → copy the connection string and put the password in
   it. It looks like `postgresql://postgres.<ref>:<password>@aws-0-us-east-1.pooler.supabase.com:5432/postgres`.
   Use the session pooler (port 5432), not the transaction pooler (6543): the API refuses that one.
3. Keep a second, free project for development and tests. Its connection string goes in `backend/.env` on your
   computer. Never put the live one there except for step 2 below.

## 2. Load the directory into the live database (once)

From the `backend` folder on your computer, with the **live** connection string in `backend/.env`:

```
.venv\Scripts\python -m app.cli import-legacy
.venv\Scripts\python -m app.cli create-user --email you@example.org --name "Your Name" --role admin
```

The first loads `data.js` and the other data files into the `humwatan` schema and builds the search index. It
refuses to run if people are already there. The second asks for a password (12+ characters). Put the
development connection string back in `backend/.env` afterwards.

## 3. Google Cloud, once

Create a project with billing turned on, then:

```
gcloud config set project <project-id>
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
gcloud artifacts repositories create humwatan --repository-format=docker --location=us-east4

gcloud iam service-accounts create humwatan-api --display-name="Humwatan API"
gcloud iam service-accounts create humwatan-web --display-name="Humwatan site"
gcloud iam service-accounts create humwatan-deploy --display-name="Humwatan deploys"
```

**The database secret.** In the console, **Secret Manager → Create secret**, name `humwatan-database-url`, and
paste the live connection string as the value (pasting it there keeps it out of your shell history). Then let
the API, and only the API, read it:

```
gcloud secrets add-iam-policy-binding humwatan-database-url --member=serviceAccount:humwatan-api@<project-id>.iam.gserviceaccount.com --role=roles/secretmanager.secretAccessor
```

**What deploys may do:** push images, deploy the two services, run them as their own accounts, write logs.

```
gcloud projects add-iam-policy-binding <project-id> --member=serviceAccount:humwatan-deploy@<project-id>.iam.gserviceaccount.com --role=roles/run.admin
gcloud projects add-iam-policy-binding <project-id> --member=serviceAccount:humwatan-deploy@<project-id>.iam.gserviceaccount.com --role=roles/artifactregistry.writer
gcloud projects add-iam-policy-binding <project-id> --member=serviceAccount:humwatan-deploy@<project-id>.iam.gserviceaccount.com --role=roles/logging.logWriter
gcloud iam service-accounts add-iam-policy-binding humwatan-api@<project-id>.iam.gserviceaccount.com --member=serviceAccount:humwatan-deploy@<project-id>.iam.gserviceaccount.com --role=roles/iam.serviceAccountUser
gcloud iam service-accounts add-iam-policy-binding humwatan-web@<project-id>.iam.gserviceaccount.com --member=serviceAccount:humwatan-deploy@<project-id>.iam.gserviceaccount.com --role=roles/iam.serviceAccountUser
```

## 4. The first deploy

From the repository folder:

```
gcloud builds submit --config deploy/cloudbuild.yaml .
```

This uploads the code (without anything git ignores, see `.gcloudignore`), builds both images and deploys
them, in about five minutes. Then:

```
gcloud run services describe humwatan-web --region=us-east4 --format="value(status.url)"
```

Open that `...run.app` address: the directory, search, profiles, the alumni card and
`/widget.html?school=nust` should all work, and `/no-such-page` should show the 404 page.

If deploying says it can't allow public access (`allUsers`), your organization has a policy against it; an
organization admin can make an exception for this project.

## 5. Deploy on every push

In the console, **Cloud Build → Triggers → Create trigger**:

- Source: connect the GitHub repository `EhsanMalik360/pakistani-academians-in-usa` (one-time GitHub approval).
- Event: push to a branch, branch `^production$`.
- Configuration: Cloud Build file, `deploy/cloudbuild.yaml`.
- Service account: `humwatan-deploy`.

From then on, pushing to `production` puts it live. A failed build changes nothing: the services keep the last
version that deployed.

## 6. humwatan.org

1. Prove you own the domain: `gcloud domains verify humwatan.org` (it opens Google Search Console; add the TXT
   record it gives you at your DNS provider).
2. Map it, plus `www` (which Cloud Run serves the same site on):

   ```
   gcloud beta run domain-mappings create --service=humwatan-web --domain=humwatan.org --region=us-east4
   gcloud beta run domain-mappings create --service=humwatan-web --domain=www.humwatan.org --region=us-east4
   ```

3. Each command prints the DNS records to add (A and AAAA for `humwatan.org`, a CNAME for `www`). Add them at
   your DNS provider. Google issues the HTTPS certificate by itself, usually within an hour.

Point people from the old GitHub Pages address when you're ready: `main` and its Pages site are untouched.

---

## Day to day

| | |
|---|---|
| Logs | Console → Cloud Run → the service → **Logs**, or `gcloud run services logs read humwatan-api --region=us-east4` |
| Undo a bad deploy | Console → Cloud Run → the service → **Revisions** → send all traffic to the previous one, or `gcloud run services update-traffic humwatan-web --region=us-east4 --to-revisions=<revision>=100` |
| Add an editor | With the live connection string in `backend/.env`: `python -m app.cli create-user --email them@example.org --role editor` (or `POST /api/admin/users` as an admin) |
| Rebuild search | `python -m app.cli reindex`, the same way |
| Database tables | Supabase → Table editor → schema `humwatan` |

**Database changes.** A new *table* needs nothing: the API creates it when it starts. A new *column* on an
existing table needs one statement in Supabase's **SQL editor** before you deploy, e.g.
`ALTER TABLE humwatan.people ADD COLUMN ...`.

**Backups.** Supabase backs up the database every day (Pro keeps 7 days; point-in-time recovery is an add-on).
Restore from **Database → Backups**. For a copy of your own, run `pg_dump` with the connection string now and then.

**Cost.** At this traffic the two services usually stay within Cloud Run's free allowance, and they cost nothing
while no one visits. Supabase Pro is about $25 a month. After a quiet spell the first visitor waits a few seconds
while the site starts; `--min-instances=1` on `humwatan-web` in `cloudbuild.yaml` avoids that for a few dollars
a month.

**Sign-in and suggestion limits.** They count attempts per visitor address, in the database, so all copies of
the API share them. Requests that come through the site (`humwatan.org/api/...`) all reach the API from the site's
own servers, so for those the limits count everyone together: 10 failed sign-ins in 15 minutes locks sign-in for
everyone for a while. That errs on the safe side. An editor tool should call the API's own `...run.app` address,
where each visitor is counted separately.
