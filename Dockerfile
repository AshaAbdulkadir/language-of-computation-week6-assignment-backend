# Library API image. The official python image is published for both
# linux/arm64 (Apple silicon) and linux/amd64 (most Windows computers).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt requirements-dev.txt ./
RUN pip install --root-user-action=ignore -r requirements.txt -r requirements-dev.txt \
    && pip check

COPY pytest.ini ./
COPY module4 ./module4
COPY app ./app
COPY tests ./tests

# Run as an unprivileged user. The application files stay owned by root,
# so the running process cannot change them.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser
USER appuser

EXPOSE 8000

# Initialize the database if needed, then serve the API. No shell script is
# involved, so Windows line endings can never break container startup.
CMD ["python", "-m", "app.main"]
