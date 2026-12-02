FROM node:22.21.1 AS builder

WORKDIR /app/sau_frontend

RUN npm config set registry https://registry.npmmirror.com

COPY sau_frontend/package.json sau_frontend/package-lock.json* ./
RUN npm install

COPY sau_frontend .
# Same-origin API when UI is served by web_api
ENV VITE_API_BASE_URL=/api
RUN npm run build


FROM python:3.10.19

WORKDIR /app

ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright
ENV PYTHONPATH=/app

RUN apt-get update && apt-get install -y --no-install-recommends libnss3 \
    libnspr4 \
    libdbus-1-3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libatspi2.0-0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libxkbcommon0 \
    libasound2 && rm -rf /var/lib/apt/lists/*

RUN pip config set global.index-url https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple

COPY pyproject.toml README.md ./
COPY sau_cli.py cli_main.py conf.example.py ./
COPY sau_commands ./sau_commands
COPY uploader ./uploader
COPY utils ./utils
COPY myUtils ./myUtils
COPY web_api ./web_api

RUN pip install -e ".[web]" && playwright install chromium-headless-shell

COPY --from=builder /app/sau_frontend/dist /app/sau_frontend/dist

RUN cp conf.example.py conf.py \
    && mkdir -p /app/cookies /app/media/web_uploads /app/db /app/logs

# Persist cookies/db/media via volumes. Set SAU_WEB_TOKEN before exposing ports.
ENV SAU_WEB_TOKEN=""

EXPOSE 5409

CMD ["python", "-m", "web_api", "--host", "0.0.0.0", "--port", "5409"]
