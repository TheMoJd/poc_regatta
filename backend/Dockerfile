FROM python:3.11-slim

WORKDIR /app

# System dependencies for pymupdf + psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libffi-dev libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Entrypoint : lance les migrations avant le serveur
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

EXPOSE 8000

# Entrypoint exécute `alembic upgrade head` puis la commande CMD
ENTRYPOINT ["./entrypoint.sh"]

# Default: API server. Override dans render.yaml/docker-compose pour le worker.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
