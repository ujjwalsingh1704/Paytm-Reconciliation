FROM node:22-alpine AS frontend-build
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install
COPY frontend/ .
ENV API_URL=http://127.0.0.1:8000
RUN npm run build

FROM python:3.12-slim
WORKDIR /app

# Install Node.js 22 for Next.js standalone server
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && \
    curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    rm -rf /var/lib/apt/lists/*

# Backend setup
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/

# Frontend standalone setup
COPY --from=frontend-build /frontend/.next/standalone ./frontend/
COPY --from=frontend-build /frontend/.next/static ./frontend/.next/static
COPY --from=frontend-build /frontend/public ./frontend/public

EXPOSE 10000

CMD ["sh", "-c", "cd /app/backend && uvicorn app.main:app --host 127.0.0.1 --port 8000 & cd /app/frontend && PORT=${PORT:-10000} HOSTNAME=0.0.0.0 node server.js"]
