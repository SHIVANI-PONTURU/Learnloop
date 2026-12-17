# LearnLoop application image.
#
# This is the APP, not the sandbox. The sandbox images (python/java/gcc/r) are
# separate and are started by this container as SIBLINGS on the host's Docker
# daemon, via the socket mounted in docker-compose.yml. That is why the docker
# CLI is installed below: execution/sandbox.py shells out to `docker run`, so
# the binary must exist inside this image even though the daemon does not.
#
# Build:  docker compose build
# Run:    docker compose up -d
FROM python:3.12-slim

# Layer 1: OS packages that change almost never.
#   docker-cli  - the client only (~15 MB); the daemon lives on the host
#   curl        - container HEALTHCHECK below
#   ca-certificates - TLS to Bedrock
# --no-install-recommends keeps the image near 200 MB rather than 400 MB.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl gnupg \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/debian/gpg \
        -o /etc/apt/keyrings/docker.asc \
    && chmod a+r /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
        https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
        > /etc/apt/sources.list.d/docker.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends docker-ce-cli \
    && apt-get purge -y gnupg \
    && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Layer 2: Python dependencies, keyed only on the dependency manifest. Editing
# application code does NOT invalidate this layer, so a redeploy rebuilds in
# seconds instead of reinstalling FastAPI and boto3 every time. This is the
# single biggest factor in how fast the redeploy loop feels.
COPY pyproject.toml README.md ./
RUN mkdir -p src/learnloop \
    && touch src/learnloop/__init__.py \
    && pip install --no-cache-dir -e ".[web]" \
    && rm -rf src

# Layer 3: the application itself. Changes on every deploy, so it is last.
COPY src/ ./src/
COPY scripts/ ./scripts/

# PROJECT_ROOT in config.py resolves to /app (two levels up from
# /app/src/learnloop/config.py), so every runtime path lands under /app/data.
# docker-compose.yml mounts a volume there; without it, traces and the SQLite
# database would live in the container's writable layer and die on redeploy.
RUN mkdir -p /app/data

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

# Liveness only. /health is deliberately cheap (no Docker, no DB, no Bedrock):
# a health check that probed the sandbox would start a container every 30s and
# would restart a perfectly healthy app whenever a dependency was slow.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

# --proxy-headers + --forwarded-allow-ips: TLS terminates at Caddy, so without
# these uvicorn sees every request as plain http from the Caddy container and
# builds http:// redirect URLs on an https:// site. The allow-list is the
# compose network, which is not reachable from outside the host.
#
# --workers 1 IS LOAD-BEARING, do not raise it. Live sessions and groups are
# held in process memory (SessionManager._sessions, GroupManager._groups) and
# the mutual-model registry is a process-wide singleton (shared_coevolution).
# A second worker would be a second, divergent copy of all three: two members of
# one group could land on different workers and not see each other's messages,
# and whichever process saved last would clobber the other's learner model. The
# rehydrate layer repairs a cold miss from the trace, but it cannot merge two
# live copies. Scaling out needs shared state first, not more workers.
CMD ["uvicorn", "learnloop.web.app:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*", \
     "--workers", "1"]
