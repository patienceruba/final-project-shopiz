from django.apps import AppConfig
from asgiref.sync import sync_to_async
import asyncio

class BotConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'bot'

    # def ready(self):
    #     # Don't run this during imports or migrations
    #     import os
    #     if os.environ.get('RUN_MAIN') or not os.environ.get('DJANGO_SETTINGS_MODULE'):
    #         return
            
    #     # Run the setup in a separate thread to avoid async issues
    #     self.setup_chatbot_user()

    def setup_chatbot_user(self):
        """Setup chatbot user in a synchronous way"""
        try:
            from django.contrib.auth.models import User
            from django.db import connections
            from django.db.utils import OperationalError
            
            # Check if database is ready
            try:
                connections['default'].ensure_connection()
            except OperationalError:
                print("Database not ready, skipping chatbot user setup")
                return
                
            # Create chatbot user if it doesn't exist
            if not User.objects.filter(username="chatbot").exists():
                User.objects.create_user(
                    username="chatbot",
                    password="chatbotpassword123",
                    is_staff=False,
                    is_superuser=False
                )
                print("Chatbot user created successfully")
            else:
                print("Chatbot user already exists")
                
        except Exception as e:
            print(f"Error setting up chatbot user: {e}")