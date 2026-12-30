# One image for a trial with friends: website, app (web build), admin pages and server. Build it from the root:
#   docker build -f deploy/trial/Dockerfile -t lamma-trial .
FROM node:22-slim AS app
WORKDIR /src/mobile
COPY mobile/package.json mobile/package-lock.json ./
COPY mobile/scripts/ scripts/
RUN mkdir -p src/map && npm ci --no-audit --no-fund
COPY mobile/ ./
ENV EXPO_BASE_URL=/app EXPO_PUBLIC_API_URL=/api/v1 EXPO_NO_TELEMETRY=1 CI=1
RUN npx expo export --platform web --output-dir /out

FROM node:22-slim AS admin
WORKDIR /src/admin-web
COPY admin-web/package.json admin-web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY admin-web/ ./
ENV VITE_API_URL=/api/v1
RUN npx vite build --base=/admin/ --outDir /out --emptyOutDir

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 LOCAL_MEDIA_ROOT=/data/media SITE_ROOT=/srv/site
WORKDIR /srv/backend
COPY backend/requirements.lock ./
RUN pip install --require-hashes --only-binary :all: -r requirements.lock
COPY backend/ ./
COPY deploy/trial/serve.py ./
COPY website/ /srv/site/
COPY --from=app /out /srv/site/app
COPY --from=admin /out /srv/site/admin
# The website talks to this server, and every text file gets a packed copy.
RUN rm -rf /srv/site/3d /srv/site/README.md \
 && sed -i "s#^export const API = .*#export const API = '/api/v1';#; s#^export const APP = .*#export const APP = '/app/';#" /srv/site/market/config.js \
 && sed -i "s#^const APP = .*#const APP = '/app/';#" /srv/site/site.js \
 && find /srv/site -type f \( -name '*.js' -o -name '*.mjs' -o -name '*.css' -o -name '*.html' -o -name '*.svg' -o -name '*.json' -o -name '*.ttf' \) -size +1k -exec gzip -k9 {} + \
 && useradd --system --uid 10001 app && mkdir -p /data/media && chown -R app /data
USER app
EXPOSE 8000
CMD ["python", "serve.py"]
