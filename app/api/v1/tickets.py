from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
from app.config.database import get_firebase_db
import logging
from datetime import datetime

router = APIRouter(prefix="/tickets", tags=["tickets"])

class StaffInfo(BaseModel):
    staff_id: str
    staff_name: str
    email: str
    department: str
    position: str
    salary: int
    join_date: str
    profile_picture: str
    status: str
    created_at: Any

class TicketInfo(BaseModel):
    ticket_id: str
    conci_id: str
    room_id: str
    content: str
    department: str
    status: str
    created_at: Any
    assigned: List[str]
    assigned_staff: List[StaffInfo]

class TicketsResponse(BaseModel):
    tickets: List[TicketInfo]
    status: str = "success"
    total_count: int

class UpdateTicketRequest(BaseModel):
    action: str  # "claim" or "resolve"
    staff_id: str
    ticket_id: str
    is_chargable: Optional[bool] = False
    charge: Optional[float] = 0

class UpdateTicketResponse(BaseModel):
    status: str = "success"
    message: str
    ticket: Optional[TicketInfo] = None

@router.get("/health")
async def tickets_health():
    """Health check endpoint for tickets service"""
    return {"status": "healthy", "service": "tickets"}

@router.get("/test")
async def test_firebase_connection():
    """Test endpoint to check Firebase connection and collections"""
    try:
        logging.info("🧪 Testing Firebase connection")
        
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db:
            return {"error": "Database instance is None"}
        
        if not db.is_connected():
            return {"error": "Database is not connected"}
        
        # Test getting collections
        try:
            tickets_ref = db.get_collection("tickets")
            logging.info(f"🧪 Tickets collection reference: {tickets_ref}")
            
            staffs_ref = db.get_collection("staffs")
            logging.info(f"🧪 Staffs collection reference: {staffs_ref}")
            
            # Try to get a sample document
            try:
                tickets_docs = list(tickets_ref.stream())
                logging.info(f"🧪 Tickets count: {len(tickets_docs)}")
                
                staffs_docs = list(staffs_ref.stream())
                logging.info(f"🧪 Staffs count: {len(staffs_docs)}")
                
                return {
                    "status": "success",
                    "tickets_count": len(tickets_docs),
                    "staffs_count": len(staffs_docs),
                    "tickets_ref": str(tickets_ref),
                    "staffs_ref": str(staffs_ref)
                }
                
            except Exception as e:
                logging.error(f"🧪 Error streaming collections: {e}")
                return {"error": f"Stream error: {str(e)}"}
                
        except Exception as e:
            logging.error(f"🧪 Error getting collections: {e}")
            return {"error": f"Collection error: {str(e)}"}
            
    except Exception as e:
        logging.error(f"🧪 General error: {e}")
        return {"error": f"General error: {str(e)}"}

@router.get("/", response_model=TicketsResponse)
async def get_tickets():
    """
    Get all tickets with their assigned staff information
    
    Returns:
        TicketsResponse with all tickets and their assigned staff details
    """
    try:
        logging.info("[TICKET] Fetching all tickets from Firebase")
        
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db or not db.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available"
            )
        
        # Get all tickets from Firebase
        try:
            tickets_ref = db.get_collection("tickets")
            logging.info(f"[TICKET] Got tickets collection reference: {tickets_ref}")
            
            if not tickets_ref:
                logging.error("[TICKET] Tickets collection reference is None")
                return TicketsResponse(tickets=[], status="success", total_count=0)
            
            tickets_docs = tickets_ref.stream()
            logging.info(f"[TICKET] Got tickets stream: {tickets_docs}")
            
            if not tickets_docs:
                logging.warning("[TICKET] No tickets found in collection")
                return TicketsResponse(tickets=[], status="success", total_count=0)
                
        except Exception as e:
            logging.error(f"[TICKET] Error accessing tickets collection: {e}")
            return TicketsResponse(tickets=[], status="success", total_count=0)
        
        # Get all staff from Firebase for quick lookup
        try:
            staffs_ref = db.get_collection("staffs")
            staffs_docs = staffs_ref.stream()
            
            if not staffs_docs:
                logging.warning("[TICKET] No staff found in collection")
                return TicketsResponse(tickets=[], status="success", total_count=0)
                
        except Exception as e:
            logging.error(f"[TICKET] Error accessing staffs collection: {e}")
            return TicketsResponse(tickets=[], status="success", total_count=0)
        
        # Get all rooms from Firebase for quick lookup
        try:
            rooms_ref = db.get_collection("rooms")
            rooms_docs = rooms_ref.stream()
            
            # Create room lookup dictionary
            room_lookup = {}
            for room_doc in rooms_docs:
                if room_doc:
                    try:
                        room_data = room_doc.to_dict()
                        if room_data:
                            room_lookup[room_data.get("conci_id", "")] = room_data.get("room_id", "")
                    except Exception as e:
                        logging.warning(f"[TICKET] Error processing room document: {e}")
                        continue
        except Exception as e:
            logging.error(f"[TICKET] Error accessing rooms collection: {e}")
            room_lookup = {}
        
        # Create staff lookup dictionary
        staff_lookup = {}
        try:
            for staff_doc in staffs_docs:
                if staff_doc:
                    try:
                        staff_data = staff_doc.to_dict()
                        if staff_data:
                            staff_lookup[staff_data.get("staff_id", "")] = staff_data
                    except Exception as e:
                        logging.warning(f"[TICKET] Error processing staff document: {e}")
                        continue
        except Exception as e:
            logging.error(f"[TICKET] Error iterating staff documents: {e}")
            return TicketsResponse(tickets=[], status="success", total_count=0)
        
        tickets_list = []
        
        # Process each ticket
        try:
            for ticket_doc in tickets_docs:
                if not ticket_doc:
                    continue
                    
                try:
                    ticket_data = ticket_doc.to_dict()
                    if not ticket_data:
                        continue
                        
                    # Get assigned staff information
                    assigned_staff = []
                    assigned_ids = ticket_data.get("assigned") or []
                    
                    for staff_id in assigned_ids:
                        if staff_id in staff_lookup:
                            staff_data = staff_lookup[staff_id]
                            staff_info = StaffInfo(
                                staff_id=staff_data.get("staff_id", ""),
                                staff_name=staff_data.get("staff_name", ""),
                                email=staff_data.get("email", ""),
                                department=staff_data.get("department", ""),
                                position=staff_data.get("position", ""),
                                salary=staff_data.get("salary", 0),
                                join_date=staff_data.get("join_date", ""),
                                profile_picture=staff_data.get("profile_picture", ""),
                                status=staff_data.get("status", ""),
                                created_at=staff_data.get("created_at")
                            )
                            assigned_staff.append(staff_info)
                        else:
                            logging.warning(f"[TICKET] Staff ID {staff_id} not found in staff lookup")
                    
                    # Create ticket info with assigned staff
                    ticket_info = TicketInfo(
                        ticket_id=ticket_doc.id, # Extract ticket_id from document ID
                        conci_id=ticket_data.get("conci_id", ""),
                        room_id=room_lookup.get(ticket_data.get("conci_id", ""), ""), # Get room_id from lookup
                        content=ticket_data.get("content", ""),
                        department=ticket_data.get("department", ""),
                        status=ticket_data.get("status", ""),
                        created_at=ticket_data.get("created_at"),
                        assigned=assigned_ids,
                        assigned_staff=assigned_staff
                    )
                    
                    tickets_list.append(ticket_info)
                except Exception as e:
                    logging.warning(f"[TICKET] Error processing ticket document: {e}")
                    continue
        except Exception as e:
            logging.error(f"[TICKET] Error iterating ticket documents: {e}")
            return TicketsResponse(tickets=[], status="success", total_count=0)
        
        logging.info(f"[TICKET] Successfully retrieved {len(tickets_list)} tickets")
        
        return TicketsResponse(
            tickets=tickets_list,
            status="success",
            total_count=len(tickets_list)
        )
        
    except Exception as e:
        error_msg = f"Error fetching tickets: {e}"
        logging.error(error_msg)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while fetching tickets: {str(e)}"
        )

@router.get("/{ticket_id}")
async def get_ticket_by_id(ticket_id: str):
    """
    Get a specific ticket by ID with assigned staff information
    
    Args:
        ticket_id: The ID of the ticket to retrieve
        
    Returns:
        Single ticket with assigned staff details
    """
    try:
        logging.info(f"[TICKET] Fetching ticket {ticket_id} from Firebase")
        
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db or not db.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available"
            )
        
        # Get specific ticket from Firebase
        try:
            ticket_doc = db.get_document("tickets", ticket_id)
            ticket_data = ticket_doc.get()
            
            if not ticket_data or not ticket_data.exists:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Ticket {ticket_id} not found"
                )
            
            ticket_dict = ticket_data.to_dict()
            if not ticket_dict:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Ticket {ticket_id} data is empty"
                )
        except Exception as e:
            if "not found" in str(e).lower():
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Ticket {ticket_id} not found"
                )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error accessing ticket {ticket_id}: {str(e)}"
            )
        
        # Get room information
        room_id = ""
        try:
            rooms_ref = db.get_collection("rooms")
            rooms_docs = rooms_ref.stream()
            
            for room_doc in rooms_docs:
                if room_doc:
                    try:
                        room_data = room_doc.to_dict()
                        if room_data and room_data.get("conci_id", "") == ticket_dict.get("conci_id", ""):
                            room_id = room_data.get("room_id", "")
                            break
                    except Exception as e:
                        logging.warning(f"Error processing room document: {e}")
                        continue
        except Exception as e:
            logging.warning(f"Error accessing rooms collection: {e}")
        
        # Get assigned staff information
        assigned_staff = []
        assigned_ids = ticket_dict.get("assigned") or []
        
        for staff_id in assigned_ids:
            try:
                staff_doc = db.get_document("staffs", staff_id)
                staff_data = staff_doc.get()
                
                if staff_data and staff_data.exists:
                    staff_dict = staff_data.to_dict()
                    if staff_dict:
                        staff_info = StaffInfo(
                            staff_id=staff_dict.get("staff_id", ""),
                            staff_name=staff_dict.get("staff_name", ""),
                            email=staff_dict.get("email", ""),
                            department=staff_dict.get("department", ""),
                            position=staff_dict.get("position", ""),
                            salary=staff_dict.get("salary", 0),
                            join_date=staff_dict.get("join_date", ""),
                            profile_picture=staff_dict.get("profile_picture", ""),
                            status=staff_dict.get("status", ""),
                            created_at=staff_dict.get("created_at")
                        )
                        assigned_staff.append(staff_info)
                    else:
                        logging.warning(f"Staff data for {staff_id} is empty")
                else:
                    logging.warning(f"Staff ID {staff_id} not found")
            except Exception as e:
                logging.warning(f"Error fetching staff {staff_id}: {e}")
        
        # Create ticket info with assigned staff
        ticket_info = TicketInfo(
            ticket_id=ticket_doc.id, # Extract ticket_id from document ID
            conci_id=ticket_dict.get("conci_id", ""),
            room_id=room_id, # Add room_id
            content=ticket_dict.get("content", ""),
            department=ticket_dict.get("department", ""),
            status=ticket_dict.get("status", ""),
            created_at=ticket_dict.get("created_at"),
            assigned=assigned_ids,
            assigned_staff=assigned_staff
        )
        
        logging.info(f"[TICKET] Successfully retrieved ticket {ticket_id}")
        
        return {
            "ticket": ticket_info,
            "status": "success"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Error fetching ticket {ticket_id}: {e}"
        logging.error(error_msg)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while fetching ticket: {str(e)}"
        ) 

@router.put("/update", response_model=UpdateTicketResponse)
async def update_ticket(request: UpdateTicketRequest):
    """
    Update ticket status for staff actions
    
    Actions:
    - "claim": Add staff_id to assigned array and set status to "in_progress"
    - "resolve": Set status to "resolved"
    - "assist": Add staff_id to assigned array (doesn't change status)
    
    Args:
        request: UpdateTicketRequest with action, staff_id, and ticket_id
        
    Returns:
        UpdateTicketResponse with updated ticket information
    """
    try:
        logging.info(f"[TICKET] Updating ticket {request.ticket_id} with action: {request.action}")
        
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db or not db.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available"
            )
        
        # Get the ticket document
        try:
            ticket_doc = db.get_document("tickets", request.ticket_id)
            ticket_data = ticket_doc.get()
            
            if not ticket_data or not ticket_data.exists:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Ticket {request.ticket_id} not found"
                )
            
            ticket_dict = ticket_data.to_dict()
            if not ticket_dict:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Ticket {request.ticket_id} data is empty"
                )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error accessing ticket {request.ticket_id}: {str(e)}"
            )
        
        # Verify staff exists (optional check - staff might be stored differently)
        try:
            staff_doc = db.get_document("staffs", request.staff_id)
            if staff_doc:
                staff_data = staff_doc.get()
                if not staff_data or not staff_data.exists:
                    logging.warning(f"Staff {request.staff_id} not found in staffs collection, but proceeding anyway")
            else:
                logging.warning(f"Staff document reference for {request.staff_id} is None, but proceeding anyway")
        except Exception as e:
            logging.warning(f"Error verifying staff {request.staff_id}: {e}, but proceeding anyway")
        
        # Update ticket based on action
        update_data = {}
        
        if request.action.lower() == "claim":
            # Get current assigned array or create empty one
            current_assigned = ticket_dict.get("assigned") or []
            
            # Add staff_id if not already assigned
            if request.staff_id not in current_assigned:
                current_assigned.append(request.staff_id)
            
            update_data = {
                "assigned": current_assigned,
                "status": "in-progress"
            }
            
            message = f"Ticket claimed by staff {request.staff_id}"
            
        elif request.action.lower() == "resolve":
            update_data = {
                "status": "resolved",
                "is_chargable": request.is_chargable,
                "charge": request.charge
            }
            
            message = f"Ticket resolved by staff {request.staff_id}"
            
        elif request.action.lower() == "assist":
            # Get current assigned array or create empty one
            current_assigned = ticket_dict.get("assigned") or []
            
            # Add staff_id if not already assigned
            if request.staff_id not in current_assigned:
                current_assigned.append(request.staff_id)
            
            update_data = {
                "assigned": current_assigned
            }
            
            message = f"Staff {request.staff_id} added to assist with ticket"
            
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid action. Use 'claim', 'resolve', or 'assist'"
            )
        
        # Update the ticket in Firebase
        try:
            ticket_doc.update(update_data)
            logging.info(f"[TICKET] Successfully updated ticket {request.ticket_id}")
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error updating ticket: {str(e)}"
            )
        
        # Get updated ticket with staff information
        try:
            updated_ticket_data = ticket_doc.get()
            updated_ticket_dict = updated_ticket_data.to_dict()
            
            if not updated_ticket_dict:
                logging.error("Updated ticket data is empty")
                return UpdateTicketResponse(
                    status="success",
                    message=message
                )
            
            # Get room information
            room_id = ""
            try:
                rooms_ref = db.get_collection("rooms")
                rooms_docs = rooms_ref.stream()
                
                for room_doc in rooms_docs:
                    if room_doc:
                        try:
                            room_data = room_doc.to_dict()
                            if room_data and room_data.get("conci_id", "") == updated_ticket_dict.get("conci_id", ""):
                                room_id = room_data.get("room_id", "")
                                break
                        except Exception as e:
                            logging.warning(f"Error processing room document: {e}")
                            continue
            except Exception as e:
                logging.warning(f"Error accessing rooms collection: {e}")
            
            # Get assigned staff information
            assigned_staff = []
            assigned_ids = updated_ticket_dict.get("assigned") or []
            
            # Get all staff for lookup (more efficient than individual queries)
            try:
                staffs_ref = db.get_collection("staffs")
                staffs_docs = staffs_ref.stream()
                
                # Create staff lookup dictionary
                staff_lookup = {}
                for staff_doc in staffs_docs:
                    if staff_doc:
                        try:
                            staff_data = staff_doc.to_dict()
                            if staff_data:
                                staff_lookup[staff_data.get("staff_id", "")] = staff_data
                        except Exception as e:
                            logging.warning(f"Error processing staff document: {e}")
                            continue
                
                # Now populate assigned_staff using the lookup
                for staff_id in assigned_ids:
                    # Try exact match first
                    if staff_id in staff_lookup:
                        staff_data = staff_lookup[staff_id]
                        staff_info = StaffInfo(
                            staff_id=staff_data.get("staff_id", ""),
                            staff_name=staff_data.get("staff_name", ""),
                            email=staff_data.get("email", ""),
                            department=staff_data.get("department", ""),
                            position=staff_data.get("position", ""),
                            salary=staff_data.get("salary", 0),
                            join_date=staff_data.get("join_date", ""),
                            profile_picture=staff_data.get("profile_picture", ""),
                            status=staff_data.get("status", ""),
                            created_at=staff_data.get("created_at")
                        )
                        assigned_staff.append(staff_info)
                    else:
                        # Try to find staff with similar ID (handle format inconsistencies)
                        found_staff = None
                        for lookup_id, staff_data in staff_lookup.items():
                            # Check if IDs are similar (handle T-001 vs TOT-001)
                            if (staff_id.replace("-", "_") == lookup_id.replace("-", "_") or
                                staff_id.replace("_", "-") == lookup_id.replace("_", "-") or
                                staff_id == lookup_id):
                                found_staff = staff_data
                                break
                        
                        if found_staff:
                            staff_info = StaffInfo(
                                staff_id=found_staff.get("staff_id", ""),
                                staff_name=found_staff.get("staff_name", ""),
                                email=found_staff.get("email", ""),
                                department=found_staff.get("department", ""),
                                position=found_staff.get("position", ""),
                                salary=found_staff.get("salary", 0),
                                join_date=found_staff.get("join_date", ""),
                                profile_picture=found_staff.get("profile_picture", ""),
                                status=found_staff.get("status", ""),
                                created_at=found_staff.get("created_at")
                            )
                            assigned_staff.append(staff_info)
                            logging.info(f"Found staff {staff_id} as {found_staff.get('staff_id', '')}")
                        else:
                            logging.warning(f"Staff ID {staff_id} not found in staff lookup")
                            # Add a placeholder staff info for missing staff
                            staff_info = StaffInfo(
                                staff_id=staff_id,
                                staff_name="Unknown Staff",
                                email="",
                                department="",
                                position="",
                                salary=0,
                                join_date="",
                                profile_picture="",
                                status="unknown",
                                created_at=None
                            )
                            assigned_staff.append(staff_info)
                        
            except Exception as e:
                logging.error(f"Error getting staff lookup: {e}")
                # Fallback to individual staff queries
                for staff_id in assigned_ids:
                    try:
                        staff_doc = db.get_document("staffs", staff_id)
                        if staff_doc:
                            staff_data = staff_doc.get()
                            if staff_data and staff_data.exists:
                                staff_dict = staff_data.to_dict()
                                if staff_dict:
                                    staff_info = StaffInfo(
                                        staff_id=staff_dict.get("staff_id", ""),
                                        staff_name=staff_dict.get("staff_name", ""),
                                        email=staff_dict.get("email", ""),
                                        department=staff_dict.get("department", ""),
                                        position=staff_dict.get("position", ""),
                                        salary=staff_dict.get("salary", 0),
                                        join_date=staff_dict.get("join_date", ""),
                                        profile_picture=staff_dict.get("profile_picture", ""),
                                        status=staff_dict.get("status", ""),
                                        created_at=staff_dict.get("created_at")
                                    )
                                    assigned_staff.append(staff_info)
                    except Exception as e:
                        logging.warning(f"Error fetching staff {staff_id}: {e}")
            
            # Create updated ticket info
            updated_ticket_info = TicketInfo(
                ticket_id=request.ticket_id,
                conci_id=updated_ticket_dict.get("conci_id", ""),
                room_id=room_id, # Add room_id
                content=updated_ticket_dict.get("content", ""),
                department=updated_ticket_dict.get("department", ""),
                status=updated_ticket_dict.get("status", ""),
                created_at=updated_ticket_dict.get("created_at"),
                assigned=assigned_ids,
                assigned_staff=assigned_staff
            )
            
            return UpdateTicketResponse(
                status="success",
                message=message,
                ticket=updated_ticket_info
            )
            
        except Exception as e:
            logging.error(f"Error getting updated ticket: {e}")
            return UpdateTicketResponse(
                status="success",
                message=message
            )
        
    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Error updating ticket: {e}"
        logging.error(error_msg)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while updating ticket: {str(e)}"
        ) 