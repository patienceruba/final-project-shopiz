#!/bin/bash
set -e  # Exit if any command fails

echo "🚀 Starting Pipenv shell..."

# Ensure Pipfile exists
if [ ! -f "Pipfile" ]; then
  echo "❌ Error: No Pipfile found in this directory."
  exit 1
fi

# Launch interactive Pipenv shell
pipenv shell
