# Stage 1: build the mobile web app (served by the same server, same HTTPS address).
FROM node:22-slim AS web
WORKDIR /web
COPY app/package.json app/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY app/ ./
RUN npm run build

# Stage 2: the API server.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/data/trustmap.db \
    WEB_DIR=/app/web \
    PORT=8000

WORKDIR /app
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt

COPY server/ server/
COPY data/ data/
COPY config/ config/
COPY --from=web /web/dist web/

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

# --no-access-log: the default access log prints query strings (NFR-PR1).
CMD ["sh", "-c", "exec uvicorn trustmap.main:app --app-dir server --host 0.0.0.0 --port ${PORT} --no-access-log"]
