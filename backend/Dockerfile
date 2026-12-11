FROM python:3.11-slim

WORKDIR /app
COPY . .
RUN python -m pip install --upgrade pip && pip install --no-cache-dir fastapi "uvicorn[standard]" sqlalchemy alembic pydantic pydantic-settings python-jose python-multipart psycopg[binary] email-validator Pillow

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m app.cli seed-categories && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
