FROM python:3.12

WORKDIR /app

# Install system dependencies required for PyGObject, pygraphviz, etc.
RUN apt-get update && apt-get install -y \
    gcc \
    pkg-config \
    cmake \
    graphviz \
    graphviz-dev \
    libcairo2-dev \
    libgirepository1.0-dev \
    gobject-introspection \
    gir1.2-gtk-3.0 \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
