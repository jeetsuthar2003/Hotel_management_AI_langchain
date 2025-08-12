from fastapi import APIRouter, HTTPException, status, BackgroundTasks
from pydantic import BaseModel
from typing import Dict, Any, Optional
from app.agents.conci_agent import get_concierge_agent, convert_chat_history_to_messages, process_user_query_with_rag
from app.config.database import get_firebase_db
from app.utils.timing import (
    start_request_timing, 
    end_request_timing, 
    time_agent_execution, 
    log_timing_summary,
    reset_timing
)
from google.cloud import firestore
import logging
from contextvars import ContextVar
from murf import Murf
from app.services.guest_mood_service import get_guest_mood_service
import asyncio
import threading

# Context variable to store conci_id for tools
current_conci_id: ContextVar[str] = ContextVar('current_conci_id', default='')
# Murf client
client = Murf(
    api_key="ap2_924297d0-c065-4764-ae4b-bd202ba133e4", # Not required if you have set the environment variable MURF_API_KEY
)
router = APIRouter(prefix="/chat", tags=["chat"])

class ChatRequest(BaseModel):
    conci_id: str
    message: str

class ChatResponse(BaseModel):
    response: str
    conci_id: str
    status: str = "success"
    audio_url: Optional[str] = None

async def run_mood_analysis_async(conci_id: str, message: str):
    """Run mood analysis asynchronously without blocking the main process"""
    try:
        guest_mood_service = get_guest_mood_service()
        await guest_mood_service.analyze_and_log_mood(conci_id, message)
    except Exception as e:
        logging.error(f"Error in mood analysis background task: {e}")

def run_mood_analysis_in_thread(conci_id: str, message: str):
    """Run mood analysis in a separate thread to avoid event loop issues"""
    try:
        # Import here to avoid circular imports
        from app.services.guest_mood_service import get_guest_mood_service
        
        # Get the service and run the synchronous analysis
        guest_mood_service = get_guest_mood_service()
        guest_mood_service.analyze_and_log_mood_sync(conci_id, message)
        
    except Exception as e:
        logging.error(f"Error in mood analysis background task: {e}")

async def get_chat_history_async(conci_id: str) -> list:
    """Get chat history asynchronously"""
    db = get_firebase_db()
    if not db.is_connected():
        return []
    
    try:
        doc_ref = db.get_document("chat_sessions", conci_id)
        doc = await asyncio.to_thread(doc_ref.get)
        if doc.exists:
            doc_data = doc.to_dict()
            if doc_data:
                return doc_data.get("chat_history", [])
    except Exception as e:
        logging.warning(f"Could not retrieve chat history for {conci_id}: {e}")
    
    return []

async def save_chat_history_async(conci_id: str, chat_history: list) -> None:
    """Save chat history asynchronously"""
    db = get_firebase_db()
    if not db.is_connected():
        return
    
    try:
        doc_ref = db.get_document("chat_sessions", conci_id)
        await asyncio.to_thread(
            doc_ref.set,
            {
                "chat_history": chat_history,
                "last_updated": firestore.SERVER_TIMESTAMP
            },
            merge=True
        )
    except Exception as e:
        logging.warning(f"Could not save chat history for {conci_id}: {e}")

async def generate_audio_async(text: str) -> Optional[str]:
    """Generate audio asynchronously"""
    try:
        # res = await asyncio.to_thread(
        #     client.text_to_speech.generate,
        #     text=text,
        #     voice_id="en-US-natalie"
        # )
        # return res.audio_file
        return 'test_url'
    except Exception as e:
        logging.error(f"Murf API call failed: {e}")
        return None

@router.post("/", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest, background_tasks: BackgroundTasks):
    """
    Chat endpoint that processes guest messages through the concierge agent
    
    Args:
        request: ChatRequest containing conci_id and message
        background_tasks: FastAPI BackgroundTasks for async side jobs
        
    Returns:
        ChatResponse with the agent's response
    """
    # Start timing for this request
    timing_metrics = start_request_timing()
    
    try:
        logging.info(f"\n\n NEW REQUEST [{request.conci_id}]: {request.message}")
        
        # Set the conci_id in context for tools to access
        current_conci_id.set(request.conci_id)
        
        # Get chat history asynchronously
        chat_history = await get_chat_history_async(request.conci_id)
        
        # Process the message through the RAG-integrated agent with timing
        with time_agent_execution():
            # Use the new RAG-integrated agent processing
            rag_result = await process_user_query_with_rag(
                user_input=request.message,
                conci_id=request.conci_id,
                chat_history=chat_history
            )
        
        # Check if RAG processing was successful
        if not rag_result["success"]:
            logging.error(f"RAG agent processing failed: {rag_result.get('error', 'Unknown error')}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Agent processing failed: {rag_result.get('error', 'Unknown error')}"
            )
        
        # Extract the response text
        agent_response = rag_result.get("response", "I apologize, but I couldn't process your request.")
        
        # Log RAG context usage
        if rag_result.get("rag_context_used"):
            logging.info(f"✅ RAG context was used for query: '{request.message}'")
        else:
            logging.info(f"ℹ️ No RAG context found for query: '{request.message}'")
        
        # Prepare updated chat history
        if chat_history is None:
            chat_history = []
        
        # Append the user's message
        chat_history.append({"role": "user", "content": request.message})

        # Create the assistant's message
        # Note: The new RAG function doesn't return intermediate_steps in the same format
        # We'll create a simpler assistant message for now
        assistant_message = {
            "role": "assistant", 
            "content": agent_response,
            "rag_context_used": rag_result.get("rag_context_used", False),
            "metadata": rag_result.get("metadata", {})
        }
        
        chat_history.append(assistant_message)
        
        # Run TTS and save chat history concurrently
        tts_task = asyncio.create_task(generate_audio_async(agent_response))
        save_task = asyncio.create_task(save_chat_history_async(request.conci_id, chat_history))


        tts_task = asyncio.create_task(generate_audio_async(agent_response))
        save_task = asyncio.create_task(save_chat_history_async(request.conci_id, chat_history))
        
        # Wait for both to complete
        audio_url, _ = await asyncio.gather(tts_task, save_task)
        
        # --- Launch mood analysis as a background task ---
        background_tasks.add_task(run_mood_analysis_in_thread, request.conci_id, request.message)
        # -------------------------------------------------
        
        # End timing and log summary
        end_request_timing()
        log_timing_summary(request.conci_id, request.message, agent_response)
        
        return ChatResponse(
            response=agent_response,
            conci_id=request.conci_id,
            status="success",
            audio_url=audio_url
        )
        
    except Exception as e:
        # End timing even on error
        end_request_timing()
        
        error_msg = f"Error processing chat request: {e}"
        logging.error(error_msg)
        
        # Log timing summary for failed requests too
        log_timing_summary(request.conci_id, request.message, f"ERROR: {str(e)}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while processing your request: {str(e)}"
        )
    finally:
        # Reset timing for next request
        reset_timing()

@router.get("/health")
async def chat_health():
    """Health check endpoint for chat service"""
    return {"status": "healthy", "service": "chat"}

@router.get("/mood-log/{guest_id}")
async def get_guest_mood_log(guest_id: str):
    """
    Get the mood log for a specific guest
    
    Args:
        guest_id: The guest ID to get mood log for
        
    Returns:
        Dictionary with guest info and mood log
    """
    try:
        from app.services.guest_mood_service import get_guest_mood_service
        
        guest_mood_service = get_guest_mood_service()
        db = get_firebase_db()
        
        if not db.is_connected():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available"
            )
        
        # Query guests collection to find document with matching guest_id field
        guests_collection = db.get_collection("guests")
        guest_query = guests_collection.where("guest_id", "==", guest_id).limit(1)
        guest_docs = guest_query.get()
        
        if not guest_docs:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Guest not found with guest_id: {guest_id}"
            )
        
        guest_doc = guest_docs[0]
        guest_data = guest_doc.to_dict()
        
        if not guest_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No guest data found for guest_id: {guest_id}"
            )
        
        # Get mood log
        mood_log = guest_data.get("mood_log", [])
        
        return {
            "guest_id": guest_id,
            "guest_name": guest_data.get("guest_name", ""),
            "mood_log": mood_log,
            "total_mood_entries": len(mood_log),
            "last_mood_update": guest_data.get("last_mood_update")
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logging.error(f"Error getting mood log: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving mood log: {str(e)}"
        )

# Function to get current conci_id (for use in tools)
def get_current_conci_id() -> str:
    return current_conci_id.get() 