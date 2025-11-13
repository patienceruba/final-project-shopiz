# models.py
from django.db import models
from django.conf import settings
from django.contrib.auth import get_user_model


class Conversation(models.Model):
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="client_conversations",
        limit_choices_to={'role': 'client'},
        on_delete=models.CASCADE
    )
    support = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="support_conversations",
        limit_choices_to={'role': 'support'},
        on_delete=models.CASCADE
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['client', 'support'],
                name='unique_client_support_conversation'
            )
        ]

    def __str__(self):
        return f"Chat: {self.client.username} ↔ {self.support.username}"
    
    @property
    def last_message(self):
        return self.messages.order_by('-timestamp').first()


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, related_name="messages", on_delete=models.CASCADE)
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="sent_messages", on_delete=models.CASCADE)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="received_messages", on_delete=models.CASCADE)
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.sender.username} → {self.recipient.username}: {self.content[:30]}"






class KnowledgeBase(models.Model):
    question = models.TextField()
    answer = models.TextField()
    embedding = models.JSONField(null=True, blank=True)  # Store embeddings if needed
    
    def __str__(self):
        return self.question[:50]  # Show first 50 characters of question