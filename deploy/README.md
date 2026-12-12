# Deploying Hum Watan: Cloud Run + Supabase

```
visitor ──HTTPS──▶ Cloud Run: humwatan-web (Next.js) ── /api/*, /data.js, ... ──▶ Cloud Run: humwatan-api (FastAPI)
   humwatan.org                                                                          │
                                                                                         ▼
                                                                       Supabase Postgres, schema "humwatan"
```

| Piece | Where | What |
|---|---|---|
| The site | Cloud Run service `humwatan-web`, `us-west1` | `frontend/Dockerfile`. Passes data requests to the API. |
| The API | Cloud Run service `humwatan-api`, `us-west1` | `backend/Dockerfile`. The only thing that talks to the database. |
| The database | Supabase project in **West US (Oregon)**, `us-west-2` | Tables in the `humwatan` schema, not `public`, so Supabase's Data API never serves them. |
| The database password | Secret Manager: `humwatan-database-url` | Given to the API only. |
| Deploys | `deploy/cloudbuild.yaml` | Builds and deploys both services on every push to `production`. |

Both regions are in Oregon, so each database query takes a millisecond or two more than a local one. Keep the
two together: if the database ever moves region, move Cloud Run with it (`_REGION` in `cloudbuild.yaml`, plus the
image repository and the secret below).

Below, replace `<project-id>` with your Google Cloud project's ID. Commands are for the
[gcloud CLI](https://cloud.google.com/sdk/docs/install), signed in with `gcloud auth login`.

---

## 1. Supabase

The live database is the Supabase project already used for development, in **West US (Oregon)**. Its connection
string is the `.env` file's on your computer: **Connect** (top of the dashboard) → **Session pooler**, which looks
like `postgresql://postgres.<ref>:<password>@aws-1-us-west-2.pooler.supabase.com:5432/postgres`. Use the session
pooler (port 5432), not the transaction pooler (6543): the API refuses that one.

- On the free plan a project pauses after a week with little activity, and keeps fewer backups. Visitors count
  as activity, but the **Pro** plan avoids the risk.
- The tests use the same database, each in a throwaway schema named `hwtest_...`. They never touch the site's
  `humwatan` schema. To keep them off the live database altogether, make a second, free project and put its
  connection string in `HUMWATAN_TEST_DATABASE_URL`.

## 2. The directory and the first admin (once)

The directory is already loaded into the `humwatan` schema. On a new, empty database you would load it from the
`backend` folder with `.venv\Scripts\python -m app.cli import-legacy` (it refuses to run if people are already
there).

Create your own admin account, from the `backend` folder:

```
.venv\Scripts\python -m app.cli create-user --email you@example.org --name "Your Name" --role admin
```

It asks for a password (12+ characters).

## 3. Google Cloud, once

Create a project with billing turned on, then:

```
gcloud config set project <project-id>
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com
gcloud artifacts repositories create humwatan --repository-format=docker --location=us-west1

gcloud iam service-accounts create humwatan-api --display-name="Hum Watan API"
gcloud iam service-accounts create humwatan-web --display-name="Hum Watan site"
gcloud iam service-accounts create humwatan-deploy --display-name="Hum Watan deploys"
```

**The database secret.** Create it empty, kept in `us-west1`, and let the API, and only the API, read it:

```
gcloud secrets create humwatan-database-url --replication-policy=user-managed --locations=us-west1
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

`gcloud builds submit` uploads the code to a bucket named `<project-id>_cloudbuild`, and the deploy account has to
be able to read it. Create the bucket now and allow that:

```
gcloud storage buckets create gs://<project-id>_cloudbuild --location=US --uniform-bucket-level-access
gcloud storage buckets add-iam-policy-binding gs://<project-id>_cloudbuild --member=serviceAccount:humwatan-deploy@<project-id>.iam.gserviceaccount.com --role=roles/storage.objectViewer
```

The project `humwatan-org` is set up this way. On the computer that set it up, gcloud has a configuration of its
own for it: add `--configuration=humwatan` to each command, or run
`gcloud config configurations activate humwatan` first.

Then give it its value: in the console, **Secret Manager → humwatan-database-url → New version**, and paste the
connection string from step 1, the one in your `.env` (pasting it there keeps it out of your shell history). The API can't start
until the secret has a version.

## 4. The first deploy

From the repository folder:

```
gcloud builds submit --config deploy/cloudbuild.yaml .
```

This uploads the code (without anything git ignores, see `.gcloudignore`), builds both images and deploys
them, in about five minutes. Then:

```
gcloud run services describe humwatan-web --region=us-west1 --format="value(status.url)"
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
   gcloud beta run domain-mappings create --service=humwatan-web --domain=humwatan.org --region=us-west1
   gcloud beta run domain-mappings create --service=humwatan-web --domain=www.humwatan.org --region=us-west1
   ```

3. Each command prints the DNS records to add (A and AAAA for `humwatan.org`, a CNAME for `www`). Add them at
   your DNS provider. Google issues the HTTPS certificate by itself, usually within an hour.

Point people from the old GitHub Pages address when you're ready: `main` and its Pages site are untouched.

---

## Day to day

| | |
|---|---|
| Logs | Console → Cloud Run → the service → **Logs**, or `gcloud run services logs read humwatan-api --region=us-west1` |
| Undo a bad deploy | Console → Cloud Run → the service → **Revisions** → send all traffic to the previous one, or `gcloud run services update-traffic humwatan-web --region=us-west1 --to-revisions=<revision>=100` |
| Add an editor | From the `backend` folder: `python -m app.cli create-user --email them@example.org --role editor` (or `POST /api/admin/users` as an admin) |
| Rebuild search | `python -m app.cli reindex`, the same way |
| Database tables | Supabase → Table editor → schema `humwatan` |

**Database changes.** A new *table* needs nothing: the API creates it when it starts. A new *column* on an
existing table needs one statement in Supabase's **SQL editor** before you deploy, e.g.
`ALTER TABLE humwatan.people ADD COLUMN ...`.

**Backups.** Supabase backs up the database every day (Pro keeps 7 days; point-in-time recovery is an add-on).
Restore from **Database → Backups**. For a copy of your own, run `pg_dump` with the connection string now and then.

**Cost.** Each service keeps one copy running (`--min-instances=1` in `cloudbuild.yaml`), so no visitor waits for
it to start: without it, the first visitor after a quiet spell waited 6 to 10 seconds. That idle copy costs roughly
$10 a month per service; set it back to 0 on either to save that. Busier times stay mostly within Cloud Run's free
allowance. Supabase Pro is about $25 a month.

**Sign-in and suggestion limits.** They count attempts per visitor address, in the database, so all copies of
the API share them. Requests that come through the site (`humwatan.org/api/...`) all reach the API from the site's
own servers, so for those the limits count everyone together: 10 failed sign-ins in 15 minutes locks sign-in for
everyone for a while. That errs on the safe side. An editor tool should call the API's own `...run.app` address,
where each visitor is counted separately.
