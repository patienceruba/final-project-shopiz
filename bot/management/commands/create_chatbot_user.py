# bot/management/commands/create_chatbot_user.py
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

class Command(BaseCommand):
    help = 'Create and setup chatbot user'

    def handle(self, *args, **options):
        User = get_user_model()
        
        # Default user data
        user_data = {
            'username': 'chatbot',
            'email': 'chatbot@example.com',
            'password': 'chatbotpassword123',
            'is_staff': False,
            'is_superuser': False,
            'is_active': True
        }
        
        # Add additional fields if they exist in the model
        additional_fields = {
            'first_name': 'Chat',
            'last_name': 'Bot',
            'role': 'support'
        }
        
        # Check which additional fields exist in the User model
        for field_name, field_value in additional_fields.items():
            if hasattr(User, field_name):
                user_data[field_name] = field_value
        
        # Check if user already exists
        if User.objects.filter(username="chatbot").exists():
            self.stdout.write(self.style.SUCCESS('Chatbot user already exists!'))
            
            # Update existing user
            try:
                chatbot_user = User.objects.get(username="chatbot")
                for field, value in user_data.items():
                    if field != 'password':  # Don't update password here
                        setattr(chatbot_user, field, value)
                chatbot_user.save()
                self.stdout.write(self.style.SUCCESS('Updated chatbot user properties!'))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error updating chatbot user: {e}'))
                
        else:
            # Create new user
            try:
                chatbot_user = User.objects.create_user(**user_data)
                self.stdout.write(self.style.SUCCESS('Chatbot user created successfully!'))
                self.stdout.write(f'Username: {chatbot_user.username}')
                self.stdout.write(f'Email: {chatbot_user.email}')
                if hasattr(chatbot_user, 'role'):
                    self.stdout.write(f'Role: {chatbot_user.role}')
                    
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Error creating chatbot user: {e}'))
                
                # Try without additional fields
                try:
                    basic_data = {
                        'username': 'chatbot',
                        'email': 'chatbot@example.com',
                        'password': 'chatbotpassword123',
                        'is_staff': False,
                        'is_superuser': False,
                        'is_active': True
                    }
                    chatbot_user = User.objects.create_user(**basic_data)
                    self.stdout.write(self.style.SUCCESS('Chatbot user created with basic fields!'))
                except Exception as e2:
                    self.stdout.write(self.style.ERROR(f'Failed to create user: {e2}'))