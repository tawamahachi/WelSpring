#!/usr/bin/env bash
set -e

echo "=========================================="
echo "Starting deployment on Azure VM..."
echo "=========================================="

cd /opt/welspring

echo "Pulling latest code from main branch..."
git fetch origin main
git reset --hard origin/main

# Ensure modern Docker Compose v2 plugin is installed to avoid v1 legacy bugs
if ! docker compose version >/dev/null 2>&1; then
    echo "Installing modern Docker Compose v2 plugin..."
    sudo mkdir -p /usr/local/lib/docker/cli-plugins
    sudo curl -SL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64" -o /usr/local/lib/docker/cli-plugins/docker-compose
    sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
fi

echo "Removing any existing web container..."
docker rm -f welspring-web 2>/dev/null || true

echo "Building and restarting web service..."
docker compose up -d --build web

echo "Cleaning up dangling Docker images..."
docker image prune -f

echo "=========================================="
echo "Deployment completed successfully!"
echo "=========================================="
