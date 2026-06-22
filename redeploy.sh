#!/bin/bash

# Exit immediately if a command exits with a non-zero status
set -e

# --- CONFIGURATION ---
APP_DIR="./"
BRANCH="main"
SERVICE_NAME="servers-dashboard"
# ---------------------

# Usage helper
usage() {
	echo "Usage: $0 -f <docker-compose-something.yml>"
	exit 1
}

# Parse args
COMPOSE_FILE=""
while getopts ":f:" opt; do
	case $opt in
		f)
			COMPOSE_FILE="$OPTARG"
			;;
		*)
			usage
			;;
	esac
done

if [ -z "$COMPOSE_FILE" ]; then
	echo "❌ Missing required -f <compose-file>"
	usage
fi

# Validate file extension
case "$COMPOSE_FILE" in
	*.yml|*.yaml) ;;
	*)
		echo "❌ Compose file must end with .yml or .yaml"
		exit 1
		;;
esac

# Validate file exists
if [ ! -f "$COMPOSE_FILE" ]; then
	echo "❌ Compose file not found: $COMPOSE_FILE"
	exit 1
fi

echo "🚀 Starting deployment for $SERVICE_NAME..."

# 1. Navigate to the project directory
cd "$APP_DIR" || { echo "❌ Directory $APP_DIR not found"; exit 1; }

# 2. Fetch latest changes and check out main
echo "📥 Fetching latest changes from Git..."
git fetch origin
git checkout $BRANCH
git pull origin $BRANCH

# 3. Rebuild only the specific service
echo "📦 Rebuilding Docker image for $SERVICE_NAME using $COMPOSE_FILE..."
docker compose -f "$COMPOSE_FILE" build $SERVICE_NAME

# 4. Re-create and restart the service gracefully
# --no-deps ensures we don't accidentally restart linked services (like a database)
# -d runs it in the background
echo "🔄 Restarting container using $COMPOSE_FILE..."
docker compose -f "$COMPOSE_FILE" up -d --no-deps $SERVICE_NAME

echo "✅ Deployment completed successfully!"