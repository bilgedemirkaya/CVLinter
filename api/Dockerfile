FROM python:3.15-slim

# WeasyPrint (PDF export) renders text through Pango; harfbuzz-subset
# embeds only the glyphs the document uses.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.10.3 /uv /bin/uv

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_NO_CACHE=1

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Only the application code — fixtures/, tests/, scripts/, and .cache/ stay
# out of the image (fixtures contain personal data).
COPY main.py ./
COPY app ./app

EXPOSE 8080
CMD ["uv", "run", "--no-sync", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
