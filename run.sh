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

# Collect static files
echo "📦 Collecting static files..."
python manage.py collectstatic --noinput

# Optional: preload SBERT (warm-up) to speed up first requests
echo "🧠 Preloading SBERT model..."
python - <<END
from bot.sbert import SBERTIndex
SBERTIndex.initialize()
print("✅ SBERT preloaded")
END

# Start Django development server
echo "🌍 Starting development server at http://127.0.0.1:8000/"
uvicorn Ecommerce.asgi:application --host 0.0.0.0 --port 8000 --reload

