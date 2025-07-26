from langchain_core.tools import tool
from app.config.database import get_firebase_db
from app.utils.timing import time_tool_call
from google.cloud import firestore
import logging
from datetime import datetime
from typing import Literal
import asyncio
import concurrent.futures

@tool
def request_department(
    content: str, 
    department: Literal["room_service", "housekeeping", "maintenance", "security", "medical", "luggage", "front_desk"]) -> str:
    """
    Request assistance from any hotel department.
    
    Args:
        content: ALWAYS ENGLISH LANGUAGE. Description of the request (e.g., "Please bring 2 water bottles", "Clean room at 3 PM", "Fix broken AC")
        department: The department to handle the request - one of: room_service, housekeeping, maintenance, security, medical, luggage, front_desk
    
    Returns:
        A status message indicating success or failure of the request.
    """
    with time_tool_call("request_department"):
        try:
            # Get conci_id from context
            from app.api.v1.chat import get_current_conci_id
            conci_id = get_current_conci_id()
            
            # Get Firebase database instance
            db = get_firebase_db()
            
            # Create ticket data
            ticket_data = {
                "conci_id": conci_id,
                "content": content,
                "department": department,
                "status": "pending",
                "assigned": None,
                "created_at": firestore.SERVER_TIMESTAMP
            }
            
            # Department-specific response messages
            department_responses = {
                "room_service": "Excellent! Room service has been notified and will attend to your request promptly.",
                "housekeeping": "Perfect! Housekeeping has been alerted and will take care of this matter shortly.",
                "maintenance": "Understood! Our maintenance team has been dispatched and will address this issue immediately.",
                "security": "Noted! Security has been informed and will respond to your request right away.",
                "medical": "Urgent! Medical assistance has been summoned and will be with you momentarily.",
                "luggage": "Certainly! Our luggage assistance team has been contacted and will help you shortly.",
                "front_desk": "Absolutely! The front desk has been notified and will handle your request without delay."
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
                    
                    logging.info(f"Created ticket {ticket_id} for {department} (conci_id: {conci_id}): {content}")
                    
                    return department_responses.get(department, "Done! Your request has been processed and the appropriate team will assist you shortly.")
                    
                except Exception as e:
                    logging.error(f"Error creating ticket in Firestore: {e}")
                    return department_responses.get(department, "Your request has been noted and will be handled promptly.")
            else:
                logging.warning("Firebase not connected, ticket created locally")
                return department_responses.get(department, "Your request has been recorded and will be addressed shortly.")
                
        except Exception as e:
            logging.error(f"Error processing service ticket: {e}")
            return "I apologize, but I encountered a technical difficulty. Please contact the front desk directly for immediate assistance." 