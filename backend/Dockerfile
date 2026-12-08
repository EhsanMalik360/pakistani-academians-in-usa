# The API, for Cloud Run. Its settings (HUMWATAN_DATABASE_URL and the rest) come from the service.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app ./app
USER nobody
EXPOSE 8080
# One process per container: Cloud Run adds containers when it gets busy. Cloud Run logs every request itself.
CMD exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port "${PORT:-8080}" --no-access-log
