from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    # Server settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True
    
    # Google AI settings
    GOOGLE_AI_API_KEY: str = "AIzaSyBQF-5qrCa2unOBX-4DexsaVbLq2KnsoKA"
    PINECONE_API_KEY: str = "pcsk_7DQvPa_Bj4mKdXMMhhTi4ZMnNdqXW8F68bKuQGptDnxbGWX66NjKjASC1hMcQbU6zdXEjw"
    PINECONE_ENVIRONMENT: str = "us-east-1"
    PINECONE_URL: str = "https://conci-tk1x5mu.svc.aped-4627-b74a.pinecone.io"
    
    # Firebase settings
    FIREBASE_PROJECT_ID: Optional[str] = None
    FIREBASE_SERVICE_ACCOUNT_PATH: str = "app/secrets/conci-c386a-firebase-adminsdk-fbsvc-5c411214c5.json"
    
    # Other settings
    LOG_LEVEL: str = "[INFO]"
    
    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore"  # Allow extra fields and ignore them
    }

# Global settings instance
settings = Settings() 