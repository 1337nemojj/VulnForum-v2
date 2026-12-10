FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DATABASE_PATH=/data/vulnfirm.db

WORKDIR /app

# Cache dependencies independently of application changes; fail on install errors.
COPY requirements.txt ./
RUN apt-get update \
    && apt-get install -y --no-install-recommends iputils-ping \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.txt \
    && pip check \
    && groupadd --gid 10001 forum \
    && useradd --uid 10001 --gid forum --no-create-home forum \
    && mkdir /data \
    && chown forum:forum /data

COPY app.py database.py triage.py ./
COPY templates/ ./templates/
COPY static/ ./static/

USER forum
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).close()"

# One process for SQLite, four threads for concurrent lab requests.
CMD ["gunicorn", "--bind=0.0.0.0:8000", "--workers=1", "--threads=4", "--timeout=30", "--worker-tmp-dir=/tmp", "--access-logfile=-", "--error-logfile=-", "app:app"]
