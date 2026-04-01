# bot/chatbot.py
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from django.apps import apps
from sentence_transformers import SentenceTransformer

# Global chatbot instance
_chatbot_instance = None

def get_chatbot():
    """
    Singleton accessor for ChatBot instance.
    """
    global _chatbot_instance
    if _chatbot_instance is None:
        _chatbot_instance = ChatBot()
    return _chatbot_instance


class ChatBot:
    def __init__(self):
        print("Initializing SentenceTransformer model...")
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        print("Model initialized successfully")

        # Load knowledge base and embeddings
        try:
            self.knowledge_base = self.load_knowledge_base()
            if not self.knowledge_base or self.embeddings.size == 0:
                print("Knowledge base is empty or embeddings missing")
            else:
                print(f"Loaded {len(self.knowledge_base)} KB items")
                print(f"Embeddings shape: {self.embeddings.shape}")
        except LookupError:
            self.knowledge_base = []
            self.embeddings = np.empty((0, 0))
            print("KnowledgeBase model not found. Using empty knowledge base.")
        except Exception as e:
            self.knowledge_base = []
            self.embeddings = np.empty((0, 0))
            print(f"Error initializing chatbot: {e}")

    def load_knowledge_base(self):
        """
        Load knowledge base from DB and convert embeddings to numeric 2D array.
        Filters out items without embeddings.
        """
        try:
            KnowledgeBase = apps.get_model('bot', 'KnowledgeBase')
            items = list(KnowledgeBase.objects.only("question", "answer", "embedding"))

            # Filter out items with missing embeddings
            valid_items = [item for item in items if item.embedding is not None]

            if not valid_items:
                self.embeddings = np.empty((0, 0))
                return []

            # Stack embeddings into 2D numeric array
            self.embeddings = np.stack(
                [np.array(item.embedding, dtype=np.float32) for item in valid_items]
            )

            print(f"Successfully loaded {len(valid_items)} KB items with embeddings")
            return valid_items

        except LookupError:
            raise LookupError("KnowledgeBase model not found")
        except Exception as e:
            print(f"Error loading knowledge base: {e}")
            self.embeddings = np.empty((0, 0))
            return []

    def generate_user_embedding(self, message):
        """
        Generate embedding for user message using SentenceTransformer.
        """
        embedding = self.model.encode([message])[0]
        print(f"Generated user embedding with shape: {embedding.shape}")
        return embedding

    def get_response(self, message):
        """
        Compute similarity between user message and knowledge base questions.
        """
        print(f"Received message: '{message}'")

        # Empty KB handling
        if not self.knowledge_base or self.embeddings.size == 0:
            response = "I don't have enough knowledge to answer that question yet. Please ask about our products or orders!"
            print(f"Returning response: '{response}'")
            return response

        user_embedding = self.generate_user_embedding(message).reshape(1, -1)

        try:
            similarities = cosine_similarity(user_embedding, self.embeddings)
            most_similar_idx = np.argmax(similarities)
            similarity_score = similarities[0][most_similar_idx]
            print(f"Most similar index: {most_similar_idx}, score: {similarity_score}")

            if similarity_score > 0.3:  # threshold for returning KB answer
                response = self.knowledge_base[most_similar_idx].answer
                print(f"Returning response: '{response}'")
                return response
            else:
                response = "I'm not sure how to answer that. Can you try asking in a different way? You can ask about products, prices, or track your orders!"
                print(f"Similarity too low. Returning: '{response}'")
                return response

        except Exception as e:
            print(f"Error calculating similarity: {e}")
            return "I encountered an error processing your question. Please try again."