FROM node:22-bookworm-slim AS dashboard
WORKDIR /ui
COPY frontend/package*.json ./
RUN --mount=type=secret,id=build_ca if [ -f /run/secrets/build_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/build_ca; fi && npm ci --no-audit --no-fund --fetch-retries=1
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/jarai
RUN useradd -m jarai && mkdir data && chown jarai:jarai data

FROM base AS worker
RUN --mount=type=secret,id=build_ca --mount=type=bind,target=/source \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi && \
    apt-get update && apt-get install -y --no-install-recommends chromium-headless-shell libatomic1 fonts-noto-core fonts-liberation ca-certificates && \
    ln -s /usr/bin/chromium-headless-shell /usr/bin/chromium && rm -rf /var/lib/apt/lists/* && \
    pip install --no-cache-dir -r /source/requirements.txt -r /source/requirements-semantic.txt && \
    cp -r /source/app /source/api /source/scripts ./ && chmod -R a+rX app api scripts
USER jarai
CMD ["python","-m","api.jobs"]

FROM base AS api
RUN --mount=type=secret,id=build_ca --mount=type=bind,target=/source --mount=type=bind,from=dashboard,source=/ui/dist,target=/dashboard \
    if [ -f /run/secrets/build_ca ]; then export PIP_CERT=/run/secrets/build_ca; fi && \
    pip install --no-cache-dir -r /source/requirements-api.txt && \
    cp -r /source/api /source/reader ./ && mkdir frontend && cp -r /dashboard frontend/dist
RUN chmod -R a+rX /srv/jarai
USER jarai
CMD ["python","-m","uvicorn","api.main:app","--host","0.0.0.0","--port","8000"]
