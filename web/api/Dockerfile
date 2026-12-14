# Site Check web API (FastAPI). Built and started with docker-compose.yml.
#
# The API only validates the polygon: QGIS Server runs the analysis, so the numbers
# always come from the same place even if this image has other PROJ or GEOS versions.
FROM python:3.12-slim

WORKDIR /app
# Exact dependencies (versions and hashes) from uv.lock; the package goes after, without dependencies.
ARG UV_VERSION=0.13.15
COPY pyproject.toml uv.lock README.md ./
RUN pip install --no-cache-dir "uv==${UV_VERSION}" \
    && uv export --frozen --extra api --no-emit-project -o /tmp/requirements.txt \
    && pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt \
    && pip uninstall -y uv && rm /tmp/requirements.txt
COPY core/site_check_core core/site_check_core
RUN pip install --no-cache-dir --no-deps .

COPY web/api/site_check_api site_check_api

RUN useradd --system --no-create-home sitecheck
USER sitecheck

EXPOSE 8000
CMD ["uvicorn", "site_check_api.app:app", "--host", "0.0.0.0", "--port", "8000"]
