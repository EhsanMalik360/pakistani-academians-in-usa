# Hum Watan web (Next.js)

The public site, served by Next.js. It is the static site's page **unchanged**: the same HTML, the same
`assets/css` and `assets/js` files, the same 404 page. The only difference is where the data comes from:
`data.js`, `publications.js`, `grants.js`, `supervision.js` and the alumni-card files are now built by the
API from its database, and Next.js passes those addresses through to it. When an editor changes a record,
the next request gets the new data (the API caches each file until the data changes).

## Run it locally

Start the API first (see `backend/README.md`), on port 8010. Then:

```
cd frontend
npm install
npm run dev        # http://127.0.0.1:3010
```

For the production build:

```
npm run build
npm run start      # http://127.0.0.1:3010
```

## Putting it on a server

See [deploy/README.md](../deploy/README.md): Cloud Run, Supabase, the domain and deploying on every push. The
container build (`Dockerfile`) sets `NEXT_OUTPUT=standalone` and takes the API's address as a build argument.

## Settings

| Variable        | Default                                                       | What it is                                           |
|-----------------|---------------------------------------------------------------|------------------------------------------------------|
| `HUMWATAN_API_URL` | `http://127.0.0.1:8010`                                       | Where the API runs. Read when you build: rebuild after changing it. |
| `SITE_URL`      | `https://humwatan.org/` | The public address, for the canonical link, sitemap and robots.txt. |

## Where things are

- `app/home-body.html`: the home page's body, copied from `index.html`.
- `app/page.tsx`: the page's title, description and the stylesheet links from `index.html`'s head.
- `app/not-found*`: the 404 page, copied from `404.html`.
- `public/assets/`, `public/widget.html`: copies of the static site's files.
- `next.config.mjs`: passes `/api/*` and the data-file addresses through to the API.

To change the page, edit these copies the same way you would have edited the static site.

## Forms

The suggestion and correction forms still post to FormSubmit, exactly as before (`HUMWATAN_CONFIG.submitTo` in
`app/home-body.html`). The API already has a review queue at `POST /api/submissions`; pointing the forms at it,
so suggestions land in the database instead of an inbox, is a small follow-up change to `assets/js`.
