FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/data/trustmap.db \
    PORT=8000

WORKDIR /app
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt

COPY server/ server/
COPY data/ data/
COPY config/ config/

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

# --no-access-log: the default access log prints query strings (NFR-PR1).
CMD ["sh", "-c", "exec uvicorn trustmap.main:app --app-dir server --host 0.0.0.0 --port ${PORT} --no-access-log"]
