from app.config.database import get_firebase_db
from app.agents.mood_analyzer import get_mood_analyzer
from google.cloud import firestore
from datetime import datetime
import logging
from typing import Dict, Any, Optional

class GuestMoodService:
    """Service to handle guest mood analysis and logging"""
    
    def __init__(self):
        self.db = get_firebase_db()
        self.mood_analyzer = get_mood_analyzer()
    
    async def analyze_and_log_mood(self, conci_id: str, message: str) -> None:
        """
        Analyze guest mood and log it to the guest's profile
        
        Args:
            conci_id: The conci_id from the chat request
            message: The guest's message to analyze
        """
        try:
            # Get guest_id from room data
            guest_id = await self._get_guest_id_from_room(conci_id)
            if not guest_id:
                logging.warning(f"Could not find guest_id for conci_id: {conci_id}")
                return
            
            # Analyze mood
            mood_analysis = await self.mood_analyzer.analyze_mood(message)
            
            # Log mood to guest profile
            await self._log_mood_to_guest(guest_id, mood_analysis)
            
            logging.info(f"🎭 Mood logged for guest {guest_id}: {mood_analysis}")
            
        except Exception as e:
            logging.error(f"Error in mood analysis and logging: {e}")
    
    def analyze_and_log_mood_sync(self, conci_id: str, message: str) -> None:
        """
        Analyze guest mood and log it to the guest's profile (synchronous version for threads)
        
        Args:
            conci_id: The conci_id from the chat request
            message: The guest's message to analyze
        """
        try:
            # Get guest_id from room data
            guest_id = self._get_guest_id_from_room_sync(conci_id)
            if not guest_id:
                logging.warning(f"Could not find guest_id for conci_id: {conci_id}")
                return
            
            # Analyze mood using synchronous method
            mood_analysis = self.mood_analyzer.analyze_mood_sync(message)
            
            # Log mood to guest profile
            self._log_mood_to_guest_sync(guest_id, mood_analysis)
            
            logging.info(f"🎭 Mood logged for guest {guest_id}: {mood_analysis}")
            
        except Exception as e:
            logging.error(f"Error in synchronous mood analysis and logging: {e}")
    
    async def _get_guest_id_from_room(self, conci_id: str) -> Optional[str]:
        """
        Get guest_id from room data using conci_id
        
        Args:
            conci_id: The conci_id to look up
            
        Returns:
            guest_id if found, None otherwise
        """
        try:
            if not self.db.is_connected():
                logging.warning("Firebase not connected")
                return None
            
            # Query rooms collection for the conci_id
            rooms_collection = self.db.get_collection("rooms")
            room_query = rooms_collection.where("conci_id", "==", conci_id).limit(1)
            room_docs = room_query.get()
            
            if not room_docs:
                logging.warning(f"No room found for conci_id: {conci_id}")
                return None
            
            room_doc = room_docs[0]
            room_data = room_doc.to_dict()
            
            if not room_data:
                logging.warning(f"No room data found for conci_id: {conci_id}")
                return None
            
            guest_id = room_data.get("guest_id")
            if not guest_id:
                logging.warning(f"No guest_id found in room data for conci_id: {conci_id}")
                return None
            
            return guest_id
            
        except Exception as e:
            logging.error(f"Error getting guest_id from room: {e}")
            return None
    
    def _get_guest_id_from_room_sync(self, conci_id: str) -> Optional[str]:
        """
        Get guest_id from room data using conci_id (synchronous version)
        
        Args:
            conci_id: The conci_id to look up
            
        Returns:
            guest_id if found, None otherwise
        """
        try:
            if not self.db.is_connected():
                logging.warning("Firebase not connected")
                return None
            
            # Query rooms collection for the conci_id
            rooms_collection = self.db.get_collection("rooms")
            room_query = rooms_collection.where("conci_id", "==", conci_id).limit(1)
            room_docs = room_query.get()
            
            if not room_docs:
                logging.warning(f"No room found for conci_id: {conci_id}")
                return None
            
            room_doc = room_docs[0]
            room_data = room_doc.to_dict()
            
            if not room_data:
                logging.warning(f"No room data found for conci_id: {conci_id}")
                return None
            
            guest_id = room_data.get("guest_id")
            if not guest_id:
                logging.warning(f"No guest_id found in room data for conci_id: {conci_id}")
                return None
            
            return guest_id
            
        except Exception as e:
            logging.error(f"Error getting guest_id from room: {e}")
            return None
    
    async def _log_mood_to_guest(self, guest_id: str, mood_analysis: Dict[str, Any]) -> None:
        """
        Log mood analysis to guest's profile in the guests collection
        
        Args:
            guest_id: The guest's ID
            mood_analysis: Dictionary with emotion, sentiment, and mood_score
        """
        try:
            if not self.db.is_connected():
                logging.warning("Firebase not connected")
                return
            
            # Query guests collection to find document with matching guest_id field
            guests_collection = self.db.get_collection("guests")
            guest_query = guests_collection.where("guest_id", "==", guest_id).limit(1)
            guest_docs = guest_query.get()
            
            if not guest_docs:
                logging.warning(f"Guest document not found for guest_id: {guest_id}")
                return
            
            guest_doc = guest_docs[0]
            guest_data = guest_doc.to_dict()
            
            if not guest_data:
                logging.warning(f"No guest data found for guest_id: {guest_id}")
                return
            
            # Get existing mood_log or create new one
            mood_log = guest_data.get("mood_log", [])
            if not isinstance(mood_log, list):
                mood_log = []
            
            # Create new mood log entry (without log_date to avoid SERVER_TIMESTAMP error)
            mood_entry = {
                "emotion": mood_analysis.get("emotion", "neutral"),
                "sentiment": mood_analysis.get("sentiment", "neutral"),
                "mood_score": mood_analysis.get("mood_score", 5.0),
                "timestamp": datetime.now().isoformat()
            }
            
            # Add to mood_log array
            mood_log.append(mood_entry)
            
            # Update guest document
            guest_doc.reference.update({
                "mood_log": mood_log,
                "last_mood_update": firestore.SERVER_TIMESTAMP
            })
            
            logging.info(f"✅ Mood logged successfully for guest {guest_id}")
            
        except Exception as e:
            logging.error(f"Error logging mood to guest: {e}")
    
    def _log_mood_to_guest_sync(self, guest_id: str, mood_analysis: Dict[str, Any]) -> None:
        """
        Log mood analysis to guest's profile in the guests collection (synchronous version)
        
        Args:
            guest_id: The guest's ID
            mood_analysis: Dictionary with emotion, sentiment, and mood_score
        """
        try:
            if not self.db.is_connected():
                logging.warning("Firebase not connected")
                return
            
            # Query guests collection to find document with matching guest_id field
            guests_collection = self.db.get_collection("guests")
            guest_query = guests_collection.where("guest_id", "==", guest_id).limit(1)
            guest_docs = guest_query.get()
            
            if not guest_docs:
                logging.warning(f"Guest document not found for guest_id: {guest_id}")
                return
            
            guest_doc = guest_docs[0]
            guest_data = guest_doc.to_dict()
            
            if not guest_data:
                logging.warning(f"No guest data found for guest_id: {guest_id}")
                return
            
            # Get existing mood_log or create new one
            mood_log = guest_data.get("mood_log", [])
            if not isinstance(mood_log, list):
                mood_log = []
            
            # Create new mood log entry (without log_date to avoid SERVER_TIMESTAMP error)
            mood_entry = {
                "emotion": mood_analysis.get("emotion", "neutral"),
                "sentiment": mood_analysis.get("sentiment", "neutral"),
                "mood_score": mood_analysis.get("mood_score", 5.0),
                "timestamp": datetime.now().isoformat()
            }
            
            # Add to mood_log array
            mood_log.append(mood_entry)
            
            # Update guest document
            guest_doc.reference.update({
                "mood_log": mood_log,
                "last_mood_update": firestore.SERVER_TIMESTAMP
            })
            
            logging.info(f"✅ Mood logged successfully for guest {guest_id}")
            
        except Exception as e:
            logging.error(f"Error logging mood to guest: {e}")

# Global service instance
_guest_mood_service: Optional[GuestMoodService] = None

def get_guest_mood_service() -> GuestMoodService:
    """Get the guest mood service (singleton pattern)"""
    global _guest_mood_service
    if _guest_mood_service is None:
        _guest_mood_service = GuestMoodService()
    return _guest_mood_service 