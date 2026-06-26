FROM python:3.12-slim AS backend
WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/backend
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt
COPY backend /app/backend
COPY storage /app/storage
EXPOSE 8100
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8100", "--app-dir", "/app/backend"]

FROM node:20-alpine AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend ./
ENV NEXT_PUBLIC_API_BASE_URL=http://localhost:8100
RUN npm run build
EXPOSE 3100
CMD ["npm", "run", "start", "--", "-p", "3100"]
