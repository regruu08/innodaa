FROM python:3.12-slim

ARG GIT_SHA=dev
ENV INNO_GIT_SHA=${GIT_SHA} \
    INNO_CLICK_REPO=/opt/click \
    PORT=7860 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

RUN useradd -m -u 1000 user

# Shallow dual-fetch: pinned Click 8.5.1 + origin/main for live upstream novelty checks
RUN git init /opt/click \
    && git -C /opt/click remote add origin https://github.com/pallets/click.git \
    && git -C /opt/click fetch --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && git -C /opt/click checkout --detach FETCH_HEAD \
    && git -C /opt/click fetch --depth 1 origin main:refs/remotes/origin/main \
    && python -m pip install --no-cache-dir --upgrade "pip>=26.2" \
    && pip install --no-cache-dir flit-core pytest==9.2.0 \
    && pip install --no-cache-dir --no-build-isolation --no-deps -e /opt/click

WORKDIR /app
COPY pyproject.toml ./
COPY factory/ ./factory/
COPY app/ ./app/
COPY runs/judge-final/ ./runs/judge-final/

RUN pip install --no-cache-dir -e ".[web]" \
    && chown -R user:user /opt/click

USER user
RUN git config --global --add safe.directory /opt/click

EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.server:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1 --no-proxy-headers"]
