#!/bin/bash
# =========================================
# Django Multi-Project Auto-Startup Script
# =========================================
# Author: Patience
# Description: Automatically create and manage systemd services
#              for multiple Django projects on one server.
# =========================================

# Ensure script is run with sudo
if [ "$EUID" -ne 0 ]; then
  echo "❌ Please run this script with sudo."
  exit 1
fi

# === Configuration Section ===
# Define your Django projects here
# Format: project_name:project_path:port
PROJECTS=(
  "project1:/home/yourusername/project1:8000"
  "project2:/home/yourusername/project2:8001"
  "project3:/home/yourusername/project3:8002"
)

# Linux user who owns the projects
USER_NAME="yourusername"

# =========================================
echo "🚀 Setting up Django projects as systemd services..."

# Loop through each project
for entry in "${PROJECTS[@]}"; do
  IFS=":" read -r NAME PATH PORT <<< "$entry"

  SERVICE_FILE="/etc/systemd/system/${NAME}.service"

  echo "🛠️  Creating service for $NAME on port $PORT..."

  # Create systemd service file
  cat > "$SERVICE_FILE" <<EOF
[Unit]
Description=$NAME Django Service
After=network.target

[Service]
User=$USER_NAME
Group=www-data
WorkingDirectory=$PATH
ExecStart=/usr/bin/python3 $PATH/manage.py runserver 0.0.0.0:$PORT
Restart=always

[Install]
WantedBy=multi-user.target
EOF

  echo "✅ Service file created: $SERVICE_FILE"

  # Enable and start the service
  systemctl daemon-reload
  systemctl enable "$NAME".service
  systemctl start "$NAME".service

  echo "✅ $NAME service started and enabled at boot."
  echo "-------------------------------------------"
done

echo "🎉 All Django services are set up successfully!"
echo "Use: sudo systemctl status project1.service to check status."
