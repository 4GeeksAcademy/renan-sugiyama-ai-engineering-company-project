#!/usr/bin/env bash
# Stops all local Nexova backend, frontend, and Docker service processes.

set -u
cd "$(dirname "$0")"

ports=(8000 8001 8002 8003 8004 8005 8006 3000 3001 3002 5173 5174)

stopped_ports=0
for port in "${ports[@]}"; do
  if command -v lsof >/dev/null 2>&1; then
    pids=$(lsof -ti ":$port" 2>/dev/null || true)
  else
    pids=""
  fi

  if [ -n "$pids" ]; then
    stopped_ports=1
    echo "Stopping processes on port $port..."
    kill $pids 2>/dev/null || true
  fi
done

if [ "$stopped_ports" -eq 1 ]; then
  echo "Waiting briefly for local processes to exit..."
  sleep 1
fi

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  if [ -f .env.telemetry ]; then
    echo "Stopping Qdrant and telemetry PostgreSQL containers..."
    docker compose --env-file .env.telemetry stop qdrant telemetry-postgres 2>/dev/null || true
  else
    echo "Stopping Qdrant and telemetry PostgreSQL containers..."
    docker compose stop qdrant telemetry-postgres 2>/dev/null || true
  fi
fi

echo "All Nexova local processes and containers have been stopped."
