# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2025-2026 Univention GmbH

# Inspired by: https://hynek.me/articles/docker-uv/

ARG UCS_BASE_IMAGE=gitregistry.knut.univention.de/univention/dev/projects/ucs-base-image/ucs-base-python
ARG UCS_BASE_IMAGE_TAG=5.3.0-build.20261210@sha256:35b5929f2327636297e7ad8c52c217aecfdc559998272b92a6b3e3ca574f8cb9

ARG UCS_DISTROLESS_IMAGE=gitregistry.knut.univention.de/univention/dev/projects/ucs-base-image/ucs-distroless-python
ARG UCS_DISTROLESS_IMAGE_TAG=5.3.0-build.20261210@sha256:4d8784734dbf464fd266c58d9b4998c578f7eebeccdb16dbb74aaeebe08b8006

###############################################
# Stage 1: build the dependencies
FROM ${UCS_BASE_IMAGE}:${UCS_BASE_IMAGE_TAG} AS build
SHELL ["/bin/bash", "-uxo", "pipefail", "-c"]

COPY --from=ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 /uv /usr/local/bin/uv

ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_PYTHON=python3.13

COPY ./pyproject.toml ./uv.lock /app/

WORKDIR /app
RUN --mount=type=cache,target=/root/.cache \
  uv sync \
    --locked \
    --no-dev \
    --no-install-project && \
  uv export --frozen --no-dev --no-hashes -o ./requirements.txt

###############################################
# Stage 2: test runner
#
# CI runs the tests from its checkout in this image; the build context holds only handler/.
FROM build AS test

ENV PATH=/app/.venv/bin:$PATH

RUN --mount=type=cache,target=/root/.cache \
  uv sync \
    --locked \
    --no-install-project

###############################################
# Stage 3: final image
#
# Distroless: no shell, so every RUN is exec-form.
# The user 1000 comes from the base image.
FROM ${UCS_DISTROLESS_IMAGE}:${UCS_DISTROLESS_IMAGE_TAG} AS final

# The entrypoint's python3.13 and the chart probes' python3 resolve to the venv interpreter.
# The distroless base has no python3 outside the venv.
ENV PATH=/app/.venv/bin:$PATH

COPY --from=build /app/requirements.txt /app/requirements.txt
COPY --from=build /app/.venv /app/.venv

COPY ./__main__.py ./database.py /app/src/
COPY ./models /app/src/models
COPY ./modules /app/src/modules
COPY ./utils /app/src/utils

WORKDIR /app/src

# The modules __main__.py imports; database.py only builds the engine at import, it does not connect.
RUN ["python3.13", "-c", "import database, models.action, models.device, modules.keycloak_poller, modules.action_maker, modules.notifier"]

ENTRYPOINT ["python3.13", "__main__.py"]
