# The public site, for Cloud Run. Built by deploy/gcp/cloudbuild.yaml, which passes the API's address.
FROM node:24-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund --loglevel=error
COPY . .
# Read while building: Next.js writes the API address into its routes, so changing it means a new build.
ARG HUMWATAN_API_URL
ARG SITE_URL=https://humwatan.org/
ENV HUMWATAN_API_URL=$HUMWATAN_API_URL SITE_URL=$SITE_URL NEXT_OUTPUT=standalone NEXT_TELEMETRY_DISABLED=1
RUN test -n "$HUMWATAN_API_URL" || { echo "Pass --build-arg HUMWATAN_API_URL=https://..." >&2; exit 1; }
RUN npm run build

FROM node:24-slim
WORKDIR /app
# Read while running too: profile pages (/people/<id>) and the sitemap fetch from the API as they're built.
ARG HUMWATAN_API_URL
ARG SITE_URL=https://humwatan.org/
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=8080 \
    HUMWATAN_API_URL=$HUMWATAN_API_URL SITE_URL=$SITE_URL
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
COPY --from=build --chown=node:node /app/public ./public
USER node
EXPOSE 8080
CMD ["node", "server.js"]
