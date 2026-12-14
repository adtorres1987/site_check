# API web de Site Check (FastAPI). Se construye y arranca con docker-compose.yml.
#
# La API solo valida el polígono: el análisis lo hace QGIS Server, así los números
# salen siempre del mismo sitio aunque aquí haya otras versiones de PROJ o GEOS.
FROM python:3.12-slim

WORKDIR /app
# Dependencias exactas (versiones y hashes) desde uv.lock; el paquete va después, sin dependencias.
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
