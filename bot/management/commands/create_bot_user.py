from django.core.management.base import BaseCommand
from django.conf import settings

class Command(BaseCommand):
    help = 'Setup chatbot user'

    def handle(self, *args, **options):
        # Get the custom user model
        User = settings.AUTH_USER_MODEL
        from django.apps import apps
        UserModel = apps.get_model(*User.split('.', 1))
        
        if not UserModel.objects.filter(username="chatbot").exists():
            UserModel.objects.create_user(
                username="chatbot",
                password="chatbotpassword123",
                is_staff=False,
                is_superuser=False
            )
            self.stdout.write(self.style.SUCCESS('Chatbot user created successfully'))
        else:
            self.stdout.write('Chatbot user already exists')