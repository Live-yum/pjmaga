FROM node:24.24.0-bookworm-slim AS ui-build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PJMAGA_DATA=/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r requirements.txt && mkdir /data && chown 10001:10001 /data
COPY pm /app/pm
COPY --from=ui-build /src/pm/static/dist /app/pm/static/dist
USER 10001:10001
VOLUME ["/data"]
EXPOSE 8765
HEALTHCHECK --interval=15s --start-period=5s --timeout=3s CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/api/health',timeout=2).read()"]
CMD ["python","-m","pm.server","--host","0.0.0.0","--port","8765"]
