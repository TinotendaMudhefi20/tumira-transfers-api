FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependencies first, so this layer is cached until requirements.txt changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

# The API runs as an unprivileged user.
RUN useradd --system --no-create-home --uid 10001 app

COPY manage.py .
COPY config ./config
COPY transfers ./transfers

USER app
EXPOSE 8000

# Settings come from environment variables. Nothing secret is baked into the image.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]
