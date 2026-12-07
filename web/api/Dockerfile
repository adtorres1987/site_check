# API web de Site Check (FastAPI). Se construye y arranca con docker-compose.yml.
#
# La API solo valida el polígono: el análisis lo hace QGIS Server, así los números
# salen siempre del mismo sitio aunque aquí haya otras versiones de PROJ o GEOS.
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY core/site_check_core core/site_check_core
RUN pip install --no-cache-dir ".[api]"

COPY web/api/site_check_api site_check_api

RUN useradd --system --no-create-home sitecheck
USER sitecheck

EXPOSE 8000
CMD ["uvicorn", "site_check_api.app:app", "--host", "0.0.0.0", "--port", "8000"]
