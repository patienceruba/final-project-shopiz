from django.core.management.base import BaseCommand
from sentence_transformers import SentenceTransformer
from bot.models import KnowledgeBase


class Command(BaseCommand):
    help = "Convert chatbot questions to embeddings and store in DB"

    def handle(self, *args, **kwargs):

        self.stdout.write("Loading SBERT model...")

        model = SentenceTransformer("all-MiniLM-L6-v2")

        data = KnowledgeBase.objects.filter(embedding__isnull=True)

        for item in data:
            embedding = model.encode(item.question).tolist()

            item.embedding = embedding
            item.save(update_fields=["embedding"])

        self.stdout.write(self.style.SUCCESS("Embeddings saved successfully!"))