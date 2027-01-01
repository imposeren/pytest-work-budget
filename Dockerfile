# The test image: Python (installed by uv), the packages of uv.lock and the package itself, installed editable.
# compose.yaml builds it once for each tested pair of a Python and a pytest version. See docs/architecture/dev-environment.md.
# Keep the uv version equal to the rev of uv-pre-commit in .pre-commit-config.yaml, as .github/workflows/test.yml does.
FROM ghcr.io/astral-sh/uv:0.13.7-debian-slim AS tests

# No default: the tested versions are listed in compose.yaml, and in .github/workflows/test.yml for CI.
ARG PYTHON_VERSION
# The dependency group of pyproject.toml that holds the pytest version.
ARG PYTEST_GROUP

# UV_PYTHON wins over the repo's .python-version, which is for the tools on the host.
# Python and the virtual environment live under /opt, outside the /repo bind mount, so the mount does
# not hide them. UV_LINK_MODE=copy because the uv cache is a separate cache mount. Bytecode is compiled
# at install time, since the container user cannot write it under /opt. That user has no home directory,
# hence HOME=/tmp.
ENV UV_PYTHON=${PYTHON_VERSION} \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp

WORKDIR /repo

COPY pyproject.toml uv.lock README.md ./

# The editable install points at /repo/src, which the bind mount supplies at run time. An empty
# package is enough to build it, and copying the source would rebuild the image on every edit.
# hatch-vcs reads the version from Git, which the image does not have, so this one command gets a fixed version.
# UV_CACHE_DIR repeats the path of the cache mount, because HOME=/tmp would move the cache away from it.
RUN --mount=type=cache,target=/root/.cache/uv \
    : "${PYTHON_VERSION:?give the build argument PYTHON_VERSION}" \
    && : "${PYTEST_GROUP:?give the build argument PYTEST_GROUP}" \
    && mkdir -p src/pytest_work_budget \
    && touch src/pytest_work_budget/__init__.py \
    && SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0 UV_CACHE_DIR=/root/.cache/uv \
        uv sync --frozen --group "${PYTEST_GROUP}" \
    && chmod -R a+rX /opt
