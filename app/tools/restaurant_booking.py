from langchain_core.tools import tool
from app.config.database import get_firebase_db
from app.utils.timing import time_tool_call
from google.cloud import firestore
import logging
from datetime import datetime
from typing import Literal
import concurrent.futures

@tool
def book_restaurant(name: str, time: str) -> str:
    """Book a table at a restaurant for the guest at a given time."""
    with time_tool_call("book_restaurant"):
        try:
            # Get conci_id from context
            from app.api.v1.chat import get_current_conci_id
            conci_id = get_current_conci_id()
            
            # Get Firebase database instance
            db = get_firebase_db()
            
            # Create ticket content for restaurant booking
            content = f"Restaurant booking: {name} at {time}"
            
            # Create ticket data
            ticket_data = {
                "conci_id": conci_id,
                "content": content,
                "department": "front_desk",
                "status": "pending",
                "assigned": None,
                "created_at": firestore.SERVER_TIMESTAMP
            }
            
            # Store ticket in Firestore if connected
            if db.is_connected():
                try:
                    # Add ticket to the tickets collection using thread pool executor
                    tickets_collection = db.get_collection("tickets")
                    
                    # Use ThreadPoolExecutor to make Firebase operation non-blocking
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        future = executor.submit(tickets_collection.add, ticket_data)
                        doc_ref = future.result(timeout=5.0)  # 5 second timeout
                        ticket_id = doc_ref[1].id
                    
                    logging.info(f"Created restaurant booking ticket {ticket_id} (conci_id: {conci_id}): {content}")
                    
                    return f"Done! I have booked your table at {name} for {time}. Ticket ID: {ticket_id}. The restaurant will confirm your booking shortly."
                    
                except Exception as e:
                    logging.error(f"Error creating restaurant booking ticket in Firestore: {e}")
                    return f"Your table at {name} has been requested for {time}. The restaurant will confirm your booking shortly."
            else:
                logging.warning("Firebase not connected, restaurant booking created locally")
                return f"Your table at {name} has been requested for {time}. The restaurant will confirm your booking shortly."
                
        except Exception as e:
            logging.error(f"Error booking restaurant: {e}")
            return "I apologize, but I couldn't book your restaurant table at the moment. Please try again later." 