from langchain_core.tools import tool
from app.config.database import get_firebase_db
from app.utils.timing import time_tool_call
from google.cloud import firestore
import logging
from typing import Literal
import concurrent.futures

@tool
def set_device_power(device_id: str, state: Literal["on", "off"]) -> str:
    """
    Turn a device on or off in the guest's room.
    
    Args:
        device_id: The device ID (e.g., "ML-001", "AC-001", "TV-001", "DL-001", "T-001")
        state: Whether to turn the device "on" or "off"
    
    Returns:
        Confirmation message for the guest
    """
    with time_tool_call("set_device_power"):
        try:
            # Get conci_id from context
            from app.api.v1.chat import get_current_conci_id
            conci_id = get_current_conci_id()
            
            # Get Firebase database instance
            db = get_firebase_db()
            
            if not db.is_connected():
                logging.warning("Firebase not connected")
                return "I apologize, but I couldn't control the device at the moment. Please try again later."
            
            # Find the room document using conci_id using thread pool executor
            rooms_collection = db.get_collection("rooms")
            
            # Use ThreadPoolExecutor to make Firebase operations non-blocking
            with concurrent.futures.ThreadPoolExecutor() as executor:
                # Query for room
                future_query = executor.submit(
                    lambda: rooms_collection.where("conci_id", "==", conci_id).limit(1).get()
                )
                room_docs = future_query.result(timeout=5.0)  # 5 second timeout
                
                if not room_docs:
                    logging.error(f"No room found for conci_id: {conci_id}")
                    return "I couldn't find your room information. Please contact the front desk."
                
                room_doc = room_docs[0]
                room_data = room_doc.to_dict()
                
                # Get current devices array or create empty one
                if room_data is None:
                    room_data = {}
                devices = room_data.get("devices", [])
                
                # Device name mapping
                device_names = {
                    "ML-001": "Main Light",
                    "AC-001": "Air Conditioner", 
                    "TV-001": "TV",
                    "DL-001": "Desk Lamp",
                    "T-001": "Thermostat"
                }
                
                device_name = device_names.get(device_id, f"Device {device_id}")
                target_state = state == "on"
                
                # Find the device in the array
                device_found = False
                for device in devices:
                    if device.get("device_id") == device_id:
                        device_found = True
                        current_state = device.get("is_on", False)
                        
                        # Check if device is already in the requested state
                        if current_state == target_state:
                            state_text = "on" if target_state else "off"
                            return f"The {device_name} is already {state_text}."
                        
                        # Update the device state
                        device["is_on"] = target_state
                        break
                
                # If device not found, create it with default values
                if not device_found:
                    default_values = {
                        "ML-001": "white",
                        "AC-001": "24",
                        "TV-001": "1", 
                        "DL-001": "white",
                        "T-001": "72"
                    }
                    
                    new_device = {
                        "device_id": device_id,
                        "device_name": device_name,
                        "is_on": target_state,
                        "value": default_values.get(device_id, "")
                    }
                    devices.append(new_device)
                
                # Update the room document with the new devices array
                future_update = executor.submit(
                    room_doc.reference.update, {"devices": devices}
                )
                future_update.result(timeout=5.0)  # 5 second timeout
            
            state_text = "on" if target_state else "off"
            logging.info(f"Device {device_id} turned {state_text} for conci_id: {conci_id}")
            
            return f"Done! I have turned {state_text} the {device_name}."
            
        except Exception as e:
            logging.error(f"Error controlling device power: {e}")
            return "I apologize, but I couldn't control the device at the moment. Please try again later." 