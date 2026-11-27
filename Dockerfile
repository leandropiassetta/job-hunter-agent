# syntax=docker/dockerfile:1.7

ARG PYTHON_IMAGE=python:3.12.14-slim-bookworm@sha256:0f5b26b9518d002b6173fd61daad821fa340635ebfec5bba471013f9ca114579

FROM ${PYTHON_IMAGE} AS dependencies

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN python -m venv /opt/venv
COPY deploy/requirements.lock /tmp/requirements.lock
RUN /opt/venv/bin/python -m pip install --requirement /tmp/requirements.lock \
    && /opt/venv/bin/python -m pip check

FROM ${PYTHON_IMAGE} AS runtime

ARG BUILD_DATE=unknown
ARG VCS_REF=unknown

LABEL org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.description="Auditable job discovery and matching service" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.source="https://github.com/leandropiassetta/job-hunter-agent" \
      org.opencontainers.image.title="Job Hunter Agent"

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 jobhunter \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin jobhunter

WORKDIR /app
COPY --from=dependencies /opt/venv /opt/venv
COPY src /app/src
COPY migrations /app/migrations
COPY alembic.ini /app/alembic.ini
COPY config /app/config
COPY --chmod=0555 deploy/render/start-web /app/deploy/render/start-web

USER 10001:10001
EXPOSE 8000
STOPSIGNAL SIGTERM

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-m", "job_hunter.api.healthcheck"]

CMD ["python", "-m", "job_hunter", "serve", "--host", "0.0.0.0", "--port", "8000"]
