FROM python:3.12-slim

WORKDIR /app

# Install build dependencies then clean up
RUN apt-get update && apt-get install -y --no-install-recommends \
        gcc \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY src/ ./src/

RUN pip install --no-cache-dir -e .

ENV PLEX_URL=""
ENV PLEX_TOKEN=""

ENTRYPOINT ["plex-mcp"]
