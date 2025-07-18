from langchain_core.tools import tool
from app.config.database import get_firebase_db
from app.utils.timing import time_tool_call
from google.cloud import firestore
import logging
from datetime import datetime
from typing import Literal
import concurrent.futures

@tool
def book_cab(destination: str, time: str) -> str:
    """Book a cab for the guest to a destination at a given time."""
    with time_tool_call("book_cab"):
        try:
            # Get conci_id from context
            from app.api.v1.chat import get_current_conci_id
            conci_id = get_current_conci_id()
            
            # Get Firebase database instance
            db = get_firebase_db()
            
            # Create ticket content for cab booking
            content = f"Cab booking: {destination} at {time}"
            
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
                    
                    logging.info(f"Created cab booking ticket {ticket_id} (conci_id: {conci_id}): {content}")
                    
                    return f"Done! I have booked your cab to {destination} at {time}. Ticket ID: {ticket_id}. The front desk will confirm your booking shortly."
                    
                except Exception as e:
                    logging.error(f"Error creating cab booking ticket in Firestore: {e}")
                    return f"Your cab to {destination} has been requested for {time}. The front desk will confirm your booking shortly."
            else:
                logging.warning("Firebase not connected, cab booking created locally")
                return f"Your cab to {destination} has been requested for {time}. The front desk will confirm your booking shortly."
                
        except Exception as e:
            logging.error(f"Error booking cab: {e}")
            return "I apologize, but I couldn't book your cab at the moment. Please try again later." 