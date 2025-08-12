from typing import Optional
import logging
from app.config.database import get_firebase_db

logger = logging.getLogger(__name__)

def get_hotel_id_by_conci_id(conci_id: str) -> Optional[str]:
    """
    Fetch hotel_id from Firebase rooms collection based on conci_id
    
    Args:
        conci_id: The concierge ID to search for (e.g., "CONCI_004")
        
    Returns:
        hotel_id if found, None otherwise
    """
    try:
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db.is_connected():
            logger.warning("Firebase not connected, cannot fetch hotel_id")
            return None
        
        # Query the rooms collection for the given conci_id
        rooms_ref = db.get_collection('rooms')
        query = rooms_ref.where('conci_id', '==', conci_id).limit(1)
        
        # Execute the query
        docs = list(query.stream())
        
        if docs:
            # Get the first (and should be only) matching document
            room_data = docs[0].to_dict()
            hotel_id = room_data.get('hotel_id')
            
            if hotel_id:
                logger.info(f"Found hotel_id '{hotel_id}' for conci_id '{conci_id}'")
                return hotel_id
            else:
                logger.warning(f"No hotel_id field found for conci_id '{conci_id}'")
                return None
        else:
            logger.warning(f"No room found with conci_id '{conci_id}'")
            return None
            
    except Exception as e:
        logger.error(f"Error fetching hotel_id for conci_id '{conci_id}': {e}")
        return None

async def get_hotel_id_by_conci_id_async(conci_id: str) -> Optional[str]:
    """
    Async wrapper for get_hotel_id_by_conci_id to be used in async contexts
    
    Args:
        conci_id: The concierge ID to search for (e.g., "CONCI_004")
        
    Returns:
        hotel_id if found, None otherwise
    """
    # Since Firebase operations are synchronous, we'll use the sync version
    # In a production environment, you might want to use aiofirestore or similar
    return get_hotel_id_by_conci_id(conci_id) 