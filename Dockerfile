FROM python:3.12-slim-bookworm
ARG KANCHAY_VERSION=unknown
RUN apt-get update && apt-get install -y --no-install-recommends \
      bubblewrap util-linux poppler-utils r-base-core git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /opt/kanchay
COPY . .
RUN python -m venv /opt/pkgenv && /opt/pkgenv/bin/pip install --no-cache-dir numpy "pandas<3" \
    && pip install --no-cache-dir -r api/requirements.txt \
    && useradd -m -u 10001 kanchay && mkdir -p /data /cache && chown kanchay /data /cache
ENV KANCHAY_VERSION=${KANCHAY_VERSION} VERIFY_PYTHON=/opt/pkgenv/bin/python VERIFY_R_PREFIX=/usr \
    VERIFY_SKIP_MATH=1 VERIFY_SKIP_REFEREE=1 VERIFY_PKG_CACHE=/cache KANCHAY_DATA=/data
USER kanchay
VOLUME /data
EXPOSE 8000
HEALTHCHECK CMD curl -fs http://127.0.0.1:8000/healthz || exit 1
CMD ["uvicorn", "api.server:app", "--host", "0.0.0.0", "--port", "8000"]
