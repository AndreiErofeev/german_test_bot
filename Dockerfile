FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# REVISION (the git SHA) exists only in deploy/deploy.sh builds; the glob
# keeps local builds without it working. GET /version reports it.
COPY pyproject.toml REVISION* ./
COPY backend ./backend
COPY migrations ./migrations
COPY alembic.ini ./
COPY content ./content
# Seeding runs in this image in prod (issue #2): python -m pipelines.seed
COPY pipelines ./pipelines

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir .

COPY entrypoint.sh ./
RUN chmod +x entrypoint.sh

# Run as an unprivileged user (issue #2).
RUN useradd --system --uid 10001 --no-create-home app
USER app

EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]
