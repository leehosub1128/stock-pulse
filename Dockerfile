FROM node:22-bookworm-slim AS web
WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/server.py ./backend/server.py
COPY backend/app ./backend/app
COPY --from=web /build/dist ./frontend/dist
ENV HOST=0.0.0.0 COOKIE_SECURE=1 STOCK_WEB_DIST=/app/frontend/dist
CMD ["python", "-u", "backend/server.py"]
