# asgi.py
import os
import django
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from channels.security.websocket import AllowedHostsOriginValidator

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Ecommerce.settings')
django.setup()

# Import routing from both apps
from bot.routing import websocket_urlpatterns as bot_patterns
from store.routing import websocket_urlpatterns as store_patterns

# Combine both routing patterns
combined_patterns = bot_patterns + store_patterns

print(f"Loaded WebSocket routes:")
print(f"  - Bot routes: {len(bot_patterns)}")
print(f"  - Store routes: {len(store_patterns)}")
print(f"  - Total routes: {len(combined_patterns)}")

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AllowedHostsOriginValidator(
        AuthMiddlewareStack(
            URLRouter(combined_patterns)
        )
    ),
})