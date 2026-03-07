#!/bin/bash
set -e  # Exit immediately if a command fails

echo "🚀 Running Django migrations and starting the server..."

# Ensure manage.py exists
if [ ! -f "manage.py" ]; then
  echo "❌ Error: manage.py not found! Run this script from your Django project root."
  exit 1
fi

# Run Django migrations
echo "⚙️ Making migrations..."
python manage.py makemigrations

echo "⚙️ Applying migrations..."
python manage.py migrate

echo "collecting statics"
python manage.py collectstatic

# Start Django server
echo "🌍 Starting development server at http://127.0.0.1:8000/"
# uvicorn Ecommerce.asgi:application --reload 0.0.0.0:8000
uvicorn Ecommerce.asgi:application --host 0.0.0.0 --port 8000 --reload
