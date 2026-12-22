#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
config=.env
if [ ! -f "$config" ] && [ -f ../ResearchMind/.env ]; then
    config=../ResearchMind/.env
fi
if [ ! -f "$config" ]; then
    echo "No .env found. Starting with local PDF and demo features only."
    config=.env.example
fi
if docker image inspect researchmind-researchmind >/dev/null 2>&1; then
    echo "Using the existing Docker image with updated source files."
    docker compose --env-file "$config" -p researchmind -f compose.yaml -f reuse.yaml up -d --no-build --force-recreate
else
    echo "No existing image. Building the standalone version."
    docker compose --env-file "$config" -p researchmind up -d --build
fi
echo "Open http://localhost:7860 after the server starts."
