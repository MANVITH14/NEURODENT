FROM node:24-bookworm-slim AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca; fi && npm ci --no-audit
COPY frontend ./
RUN npm run build

FROM python:3.12-slim-bookworm
ARG TORCH_INDEX=cpu
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 YOLO_CONFIG_DIR=/tmp/yolo YOLO_AUTOINSTALL=false MPLCONFIGDIR=/tmp/mpl
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY deployment/requirements-base.txt deployment/requirements-base.txt
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi && pip install --no-cache-dir --index-url https://download.pytorch.org/whl/${TORCH_INDEX} torch==2.8.0 torchvision==0.23.0 && pip install --no-cache-dir -r requirements.txt
COPY --chown=10001:10001 . .
COPY --from=frontend --chown=10001:10001 /web/dist frontend/dist
USER 10001
EXPOSE 3000
CMD ["python","-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","3000"]
