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
    category = models.CharField(max_length=100, blank=True, null=True)  # Add category
    keywords = models.JSONField(default=list, blank=True)  # Store keywords for better matching
    times_used = models.IntegerField(default=0)  # Track how often this knowledge is used
    helpful_count = models.IntegerField(default=0)  # Track how many times marked helpful
    not_helpful_count = models.IntegerField(default=0)  # Track unhelpful responses
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        verbose_name_plural = "Knowledge Base"
        ordering = ['-times_used']
    
    def __str__(self):
        return self.question[:50]
    
    @property
    def helpful_percentage(self):
        total = self.helpful_count + self.not_helpful_count
        if total == 0:
            return 0
        return (self.helpful_count / total) * 100