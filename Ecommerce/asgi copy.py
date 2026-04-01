import os
import django
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.auth import AuthMiddlewareStack
from channels.security.websocket import AllowedHostsOriginValidator

# Set the default Django settings module before importing anything that needs Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Ecommerce.settings')

# Configure Django settings
django.setup()

# Import routing from both apps
from bot.routing import websocket_urlpatterns as bot_websocket_urlpatterns
from store.routing import websocket_urlpatterns as store_websocket_urlpatterns

# Combine all websocket URL patterns
combined_websocket_urlpatterns = bot_websocket_urlpatterns + store_websocket_urlpatterns

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": AllowedHostsOriginValidator(
        AuthMiddlewareStack(
            URLRouter(
                combined_websocket_urlpatterns
            )
        )
    ),
})