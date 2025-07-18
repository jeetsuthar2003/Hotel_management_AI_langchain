from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from typing import Dict, Any, Optional, List
from app.config.database import get_firebase_db
import logging
from datetime import datetime

router = APIRouter(prefix="/staff", tags=["staff"])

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
    password: str

class StaffResponse(BaseModel):
    staff: List[StaffInfo]
    status: str = "success"
    total_count: int

@router.get("/health")
async def staff_health():
    """Health check endpoint for staff service"""
    return {"status": "healthy", "service": "staff"}

@router.get("/", response_model=StaffResponse)
async def get_all_staff():
    """
    Get all staff information
    
    Returns:
        StaffResponse with all staff details
    """
    try:
        logging.info("[STAFF] Fetching all staff from Firebase")
        
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db or not db.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available"
            )
        
        # Get all staff from Firebase
        try:
            staffs_ref = db.get_collection("staffs")
            staffs_docs = staffs_ref.stream()
            
            staff_list = []
            
            # Process each staff document
            for staff_doc in staffs_docs:
                if not staff_doc:
                    continue
                    
                try:
                    staff_data = staff_doc.to_dict()
                    if not staff_data:
                        continue
                        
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
                        created_at=staff_data.get("created_at"),
                        password=staff_data.get("password", "")
                    )
                    
                    staff_list.append(staff_info)
                except Exception as e:
                    logging.warning(f"[STAFF] Error processing staff document: {e}")
                    continue
            
            logging.info(f"[STAFF] Successfully retrieved {len(staff_list)} staff members")
            
            return StaffResponse(
                staff=staff_list,
                status="success",
                total_count=len(staff_list)
            )
            
        except Exception as e:
            logging.error(f"[STAFF] Error accessing staffs collection: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error accessing staff data: {str(e)}"
            )
        
    except Exception as e:
        error_msg = f"Error fetching staff: {e}"
        logging.error(error_msg)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while fetching staff: {str(e)}"
        )

@router.get("/department/{department}")
async def get_staff_by_department(department: str):
    """
    Get all staff members by department
    
    Args:
        department: The department to filter by
        
    Returns:
        StaffResponse with filtered staff details
    """
    try:
        logging.info(f"[STAFF] Fetching staff from department: {department}")
        
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db or not db.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available"
            )
        
        # Get all staff from Firebase
        try:
            staffs_ref = db.get_collection("staffs")
            staffs_docs = staffs_ref.stream()
            
            staff_list = []
            
            # Process each staff document
            for staff_doc in staffs_docs:
                if not staff_doc:
                    continue
                    
                try:
                    staff_data = staff_doc.to_dict()
                    if not staff_data:
                        continue
                    
                    # Filter by department
                    if staff_data.get("department", "").lower() == department.lower():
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
                            created_at=staff_data.get("created_at"),
                            password=staff_data.get("password", "")
                        )
                        
                        staff_list.append(staff_info)
                except Exception as e:
                    logging.warning(f"[STAFF] Error processing staff document: {e}")
                    continue
            
            logging.info(f"[STAFF] Successfully retrieved {len(staff_list)} staff from department {department}")
            
            return StaffResponse(
                staff=staff_list,
                status="success",
                total_count=len(staff_list)
            )
            
        except Exception as e:
            logging.error(f"[STAFF] Error accessing staffs collection: {e}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error accessing staff data: {str(e)}"
            )
        
    except Exception as e:
        error_msg = f"Error fetching staff by department: {e}"
        logging.error(error_msg)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while fetching staff: {str(e)}"
        )

@router.get("/{staff_id}")
async def get_staff_by_id(staff_id: str):
    """
    Get a specific staff member by ID
    
    Args:
        staff_id: The ID of the staff member to retrieve
        
    Returns:
        Single staff member details
    """
    try:
        logging.info(f"[STAFF] Fetching staff {staff_id} from Firebase")
        
        # Get Firebase database instance
        db = get_firebase_db()
        
        if not db or not db.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available"
            )
        
        # Get all staff and find by staff_id
        try:
            staffs_ref = db.get_collection("staffs")
            staffs_docs = staffs_ref.stream()
            
            for staff_doc in staffs_docs:
                if not staff_doc:
                    continue
                    
                try:
                    staff_data = staff_doc.to_dict()
                    if not staff_data:
                        continue
                    
                    # Check if this staff member matches the requested staff_id
                    if staff_data.get("staff_id", "") == staff_id:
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
                            created_at=staff_data.get("created_at"),
                            password=staff_data.get("password", "")
                        )
                        
                        logging.info(f"[STAFF] Successfully retrieved staff {staff_id}")
                        
                        return {
                            "staff": staff_info,
                            "status": "success"
                        }
                        
                except Exception as e:
                    logging.warning(f"[STAFF] Error processing staff document: {e}")
                    continue
            
            # If we get here, staff was not found
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Staff {staff_id} not found"
            )
            
        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error accessing staff data: {str(e)}"
            )
        
    except HTTPException:
        raise
    except Exception as e:
        error_msg = f"Error fetching staff {staff_id}: {e}"
        logging.error(error_msg)
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while fetching staff: {str(e)}"
        ) 