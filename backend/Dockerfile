FROM python:3.13.18-slim-trixie@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS base
RUN apt-get update \
    && apt-get install -y --no-install-recommends mecab mecab-ipadic-utf8 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.11.32
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PATH=/srv/.venv/bin:$PATH
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations

FROM base AS test
RUN uv sync --locked --no-cache
COPY tests ./tests
CMD ["pytest", "-p", "no:cacheprovider"]

FROM base AS runtime
# 名前付きボリュームは、最初に使うときにこのディレクトリの所有者を引き継ぐ
RUN useradd --system --no-create-home app && install -d -o app -g app /data
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
