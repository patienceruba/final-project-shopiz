import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from django.apps import apps
from sentence_transformers import SentenceTransformer
import torch

# Global chatbot instance
_chatbot_instance = None

def get_chatbot():
    global _chatbot_instance
    if _chatbot_instance is None:
        _chatbot_instance = ChatBot()
    return _chatbot_instance

class ChatBot:
    def __init__(self):
        # Initialize the model first
        print("Initializing SentenceTransformer model...")
        self.model = SentenceTransformer('all-MiniLM-L6-v2')
        # self.model = SentenceTransformer(
        #     'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
        # )

        print("Model initialized successfully")
        
        try:
            self.knowledge_base = self.load_knowledge_base()
            print(f"Loaded {len(self.knowledge_base)} knowledge base items")
            
            # Initialize embeddings as an empty 2D array
            self.embeddings = np.empty((0, 0))
            if self.knowledge_base:
                # Only generate embeddings if we have knowledge base items
                print("Generating embeddings for knowledge base...")
                self.embeddings = self.generate_embeddings()
                print(f"Generated embeddings with shape: {self.embeddings.shape}")
            else:
                print("Knowledge base is empty")
        except LookupError:
            self.knowledge_base = []
            self.embeddings = np.empty((0, 0))
            print("KnowledgeBase model not found. Using empty knowledge base.")
        except Exception as e:
            self.knowledge_base = []
            self.embeddings = np.empty((0, 0))
            print(f"Error initializing chatbot: {e}")
    
    def load_knowledge_base(self):
        # Check if the KnowledgeBase model exists
        try:
            KnowledgeBase = apps.get_model('bot', 'KnowledgeBase')
            # Return the actual objects, not just values
            knowledge_items = list(KnowledgeBase.objects.all())
            print(f"Found {len(knowledge_items)} items in knowledge base")
            for item in knowledge_items:
                print(f"  - {item.question}: {item.answer}")
            return knowledge_items
        except LookupError:
            # Model doesn't exist
            raise LookupError("KnowledgeBase model not found")
        except Exception as e:
            print(f"Error loading knowledge base: {e}")
            return []
    
    def generate_embeddings(self):
        # Generate embeddings for all questions in the knowledge base
        if not self.knowledge_base:
            return np.empty((0, 0))
        
        # Extract questions from knowledge base items
        questions = [item.question for item in self.knowledge_base]
        print(f"Generating embeddings for questions: {questions}")
        
        # Generate embeddings
        embeddings = self.model.encode(questions)
        print(f"Generated embeddings with shape: {embeddings.shape}")
        
        return embeddings
    
    def get_response(self, message):
        print(f"Received message: '{message}'")
        
        # Handle empty knowledge base
        if not self.knowledge_base or self.embeddings.size == 0:
            response = "I don't have enough knowledge to answer that question yet."
            print(f"Returning response: '{response}'")
            return response
        
        # Generate embedding for user message
        user_embedding = self.generate_user_embedding(message)
        print(f"User embedding shape: {user_embedding.shape}")
        
        # Ensure user_embedding is 2D
        if user_embedding.ndim == 1:
            user_embedding = user_embedding.reshape(1, -1)
        
        # Calculate similarities
        try:
            similarities = cosine_similarity(user_embedding, self.embeddings)
            print(f"Similarities: {similarities}")
            
            # Find the most similar knowledge base item
            most_similar_idx = np.argmax(similarities)
            similarity_score = similarities[0][most_similar_idx]
            print(f"Most similar index: {most_similar_idx}, score: {similarity_score}")
            
            # Only return answer if similarity is above a threshold
            if similarity_score > 0.3:  # Lowered threshold for testing
                response = self.knowledge_base[most_similar_idx].answer
                print(f"Returning response: '{response}'")
                return response
            else:
                response = "I'm not sure how to answer that. Can you try asking in a different way?"
                print(f"Similarity too low. Returning: '{response}'")
                return response
        except Exception as e:
            print(f"Error calculating similarity: {e}")
            return "I encountered an error processing your question."
    
    def generate_user_embedding(self, message):
        # Generate embedding for the user message
        embedding = self.model.encode([message])[0]
        print(f"Generated user embedding with shape: {embedding.shape}")
        return embedding