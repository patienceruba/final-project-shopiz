# generate_embeddings.py
import numpy as np
from django.core.management.base import BaseCommand
from sentence_transformers import SentenceTransformer
from bot.models import KnowledgeBase
from django.db import transaction

BATCH_SIZE = 4000  # Adjust for memory; 1000 is safe for large KB

class Command(BaseCommand):
    help = "Generate embeddings for KnowledgeBase rows that are missing them"

    def handle(self, *args, **kwargs):
        model = SentenceTransformer('all-MiniLM-L6-v2')
        qs = KnowledgeBase.objects.filter(embedding__isnull=True)
        total = qs.count()
        self.stdout.write(f"Found {total} rows with missing embeddings.")

        if total == 0:
            self.stdout.write(self.style.SUCCESS("All embeddings are already generated."))
            return

        with transaction.atomic():
            for start in range(0, total, BATCH_SIZE):
                batch = qs[start:start+BATCH_SIZE]
                for kb in batch:
                    kb.embedding = model.encode([kb.question])[0].tolist()
                    kb.save()
                self.stdout.write(f"Processed batch {start}–{min(start+BATCH_SIZE, total)}")

        self.stdout.write(self.style.SUCCESS("All missing embeddings have been generated successfully."))