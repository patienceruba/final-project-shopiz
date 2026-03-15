import os
import pandas as pd
from django.core.management.base import BaseCommand
from django.db import transaction
from bot.models import KnowledgeBase
from sentence_transformers import SentenceTransformer
import numpy as np

class Command(BaseCommand):
    help = "Load CSV data into bot_knowledgebase with embeddings"

    def handle(self, *args, **kwargs):
        # Path to CSV in app root
        app_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
        csv_path = os.path.join(app_root, "ecommerce_faq_clean.csv")

        if not os.path.exists(csv_path):
            self.stdout.write(self.style.ERROR(f"CSV not found: {csv_path}"))
            return

        # Load CSV
        df = pd.read_csv(csv_path)
        df = df[["instruction", "response"]].dropna()
        df.rename(columns={"instruction": "question", "response": "answer"}, inplace=True)
        df["question"] = df["question"].astype(str)
        df["answer"] = df["answer"].astype(str)

        # Initialize SentenceTransformer model once
        self.stdout.write("Initializing SentenceTransformer model...")
        model = SentenceTransformer('all-MiniLM-L6-v2')
        self.stdout.write("Model initialized successfully.")

        BATCH_SIZE = 2000
        total_inserted = 0

        with transaction.atomic():
            for start in range(0, len(df), BATCH_SIZE):
                batch = df.iloc[start : start + BATCH_SIZE]
                questions = batch["question"].tolist()
                
                # Generate embeddings for the batch
                embeddings = model.encode(questions)

                # Create KnowledgeBase objects
                objs = [
                    KnowledgeBase(
                        question=row["question"],
                        answer=row["answer"],
                        embedding=embeddings[i].tolist()  # store as list of floats
                    )
                    for i, (_, row) in enumerate(batch.iterrows())
                ]

                KnowledgeBase.objects.bulk_create(objs, batch_size=BATCH_SIZE)
                total_inserted += len(objs)
                self.stdout.write(f"Inserted batch {start // BATCH_SIZE + 1} ({len(objs)} rows)")

        self.stdout.write(
            self.style.SUCCESS(f"Successfully inserted {total_inserted} rows into bot_knowledgebase with embeddings.")
        )