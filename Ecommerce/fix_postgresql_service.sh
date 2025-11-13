#!/bin/bash
# Purpose: Make PostgreSQL 9.5 service act as "postgresql" on CentOS 6

echo "=== PostgreSQL 9.5 Service Alias Setup ==="

# 1. Confirm PostgreSQL-9.5 service exists
if [ ! -f /etc/init.d/postgresql-9.5 ]; then
    echo "❌ Error: /etc/init.d/postgresql-9.5 not found!"
    echo "Please verify PostgreSQL 9.5 is installed correctly."
    exit 1
fi

# 2. Create symbolic link if not already present
if [ ! -L /etc/init.d/postgresql ]; then
    echo "🔗 Creating service alias..."
    ln -s /etc/init.d/postgresql-9.5 /etc/init.d/postgresql
else
    echo "✅ Symbolic link already exists."
fi

# 3. Add to chkconfig if not registered
if ! chkconfig --list | grep -q "postgresql"; then
    echo "⚙️  Registering service with chkconfig..."
    chkconfig --add postgresql
    chkconfig postgresql on
else
    echo "✅ Service already registered in chkconfig."
fi

# 4. Start service using the alias
echo "🚀 Starting PostgreSQL using the alias..."
service postgresql start

# 5. Verify
sleep 2
echo "🔍 Verifying service status..."
service postgresql status

echo "✅ Done! You can now use 'service postgresql start|stop|restart'"
