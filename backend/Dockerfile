# One image, three commands: api (default), worker, migrate. See docker-entrypoint.sh.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Exact versions with checksums; every package comes as a ready-made wheel.
COPY requirements.lock ./
RUN pip install --require-hashes --only-binary :all: -r requirements.lock

COPY . .

# Uploaded pictures (STORAGE_PROVIDER=local) and development keys live outside the code.
RUN useradd --system --uid 10001 app \
    && mkdir -p /data/media /data/keys \
    && chown -R app /data \
    && chmod +x docker-entrypoint.sh
USER app

# Strict by default: without real secrets this image refuses to start. Local development
# opts out explicitly with APP_ENV=development (docker-compose.yml).
ENV APP_ENV=production \
    LOCAL_MEDIA_ROOT=/data/media

EXPOSE 8000
ENTRYPOINT ["./docker-entrypoint.sh"]
CMD ["api"]
