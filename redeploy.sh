#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

# --- CONFIGURATION ---
APP_DIR="./"
BRANCH="main"
SERVICE_NAME="servers-dashboard"
# ---------------------

echo "🚀 Starting deployment for $SERVICE_NAME..."

# 1. Navigate to the project directory
cd "$APP_DIR" || { echo "❌ Directory $APP_DIR not found"; exit 1; }

# Validate compose file exists
if [ ! -f "docker-compose.yml" ]; then
	echo "❌ Compose file not found: docker-compose.yml"
	exit 1
fi

# 2. Fetch latest changes and check out main
echo "📥 Fetching latest changes from Git..."
git fetch origin
git checkout $BRANCH
git pull origin $BRANCH

# 3. Rebuild only the specific service
echo "📦 Rebuilding Docker image for $SERVICE_NAME..."
docker compose build $SERVICE_NAME

# 4. Re-create and restart the service gracefully
# --no-deps ensures we don't accidentally restart linked services (like a database)
# -d runs it in the background
echo "🔄 Restarting container..."
docker compose up -d --no-deps $SERVICE_NAME

echo "✅ Deployment completed successfully!"