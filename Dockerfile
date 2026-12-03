FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
# Local-only defaults keep the assignment's one-command Docker run simple.
ENV PYTHONUNBUFFERED=1 \
    DATABASE_PATH=/app/data/solar.db \
    SESSION_HASH_KEY=local-development-only-not-a-secret-0123456789abcdef0123456789abcdef \
    SESSION_TTL_SECONDS=28800 \
    COOKIE_SECURE=false
COPY backend/ /app/backend/
COPY --from=frontend-build /app/frontend/dist/ /app/frontend/dist/
RUN pip install --no-cache-dir ./backend \
    && mkdir -p /app/data
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
Dockerfile copy