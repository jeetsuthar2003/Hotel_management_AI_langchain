import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore import Client
from app.config.settings import settings
import os
from typing import Optional

class FirebaseDB:
    _instance: Optional['FirebaseDB'] = None
    _db: Optional[Client] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(FirebaseDB, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize Firebase connection"""
        try:
            # Check if Firebase is already initialized
            if not firebase_admin._apps:
                # Check if service account file exists
                if os.path.exists(settings.FIREBASE_SERVICE_ACCOUNT_PATH):
                    cred = credentials.Certificate(settings.FIREBASE_SERVICE_ACCOUNT_PATH)
                    firebase_admin.initialize_app(cred, {
                        'projectId': settings.FIREBASE_PROJECT_ID,
                    })
                    print("Firebase initialized successfully")
                else:
                    print(f"Warning: Firebase service account file not found at {settings.FIREBASE_SERVICE_ACCOUNT_PATH}")
                    print("Firebase will not be available until the service account file is provided")
                    return
            
            # Initialize Firestore client
            self._db = firestore.client()
            print("Firestore client initialized successfully")
            
        except Exception as e:
            print(f"Error initializing Firebase: {e}")
            self._db = None
    
    @property
    def db(self) -> Optional[Client]:
        """Get Firestore database instance"""
        return self._db
    
    def is_connected(self) -> bool:
        """Check if Firebase is connected"""
        return self._db is not None
    
    def get_collection(self, collection_name: str):
        """Get a Firestore collection reference"""
        if not self.is_connected() or self._db is None:
            raise Exception("Firebase is not connected")
        return self._db.collection(collection_name)
    
    def get_document(self, collection_name: str, document_id: str):
        """Get a specific document from Firestore"""
        if not self.is_connected() or self._db is None:
            raise Exception("Firebase is not connected")
        return self._db.collection(collection_name).document(document_id)

# Global database instance
firebase_db = FirebaseDB()

# Convenience function to get database instance
def get_firebase_db() -> FirebaseDB:
    return firebase_db 