FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . \
    && mkdir -p /app/data \
    && chown -R 1000:1000 /app/data

COPY config ./config

USER 1000:1000

CMD ["python", "-m", "welcome_roles_bot"]
