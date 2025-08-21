from fastapi import FastAPI, APIRouter, Request, HTTPException, Query, BackgroundTasks
from fastapi.responses import StreamingResponse, JSONResponse, FileResponse
import tempfile
import os
import asyncio
import aiofiles
import speech_recognition as sr
from app.api.v1.chat import chat_endpoint, ChatRequest
import io
import time
from datetime import datetime
import logging
from typing import Optional
import wave
from elevenlabs import ElevenLabs
from pydantic import BaseModel
from pydub import AudioSegment

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice_upload", tags=["voice_upload"])

# Create Upload_voice directory if it doesn't exist
UPLOAD_VOICE_DIR = "Upload_voice"
os.makedirs(UPLOAD_VOICE_DIR, exist_ok=True)

# Create generated_speech directory if it doesn't exist
GENERATED_SPEECH_DIR = "generated_speech"
os.makedirs(GENERATED_SPEECH_DIR, exist_ok=True)

# TTS Request Models
class TTSRequest(BaseModel):
    text: str
    voice_id: Optional[str] = "JBFqnCBsd6RMkjVDRZzb"  # Default voice ID
    model_id: Optional[str] = "eleven_multilingual_v2"
    output_format: Optional[str] = "mp3_44100_128"
    api_key: Optional[str] = None  # Can be overridden per request

async def save_audio_async(audio_data: bytes, conci_id: str) -> None:
    """
    Asynchronously save audio file to Upload_voice folder without blocking main process
    """
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{conci_id}_{timestamp}.wav"
        filepath = os.path.join(UPLOAD_VOICE_DIR, filename)
        
        async with aiofiles.open(filepath, 'wb') as f:
            await f.write(audio_data)
        
        logger.info(f"Audio saved asynchronously: {filepath}")
    except Exception as e:
        logger.error(f"Failed to save audio file: {str(e)}")

async def generate_speech_async(text: str, voice_id: str, model_id: str, output_format: str, api_key: str, filename: str) -> None:
    """
    Asynchronously generate speech using ElevenLabs TTS and save to generated_speech folder
    """
    try:
        # Initialize ElevenLabs client
        client = ElevenLabs(api_key=api_key)
        
        # Generate speech (get MP3 from ElevenLabs)
        audio_generator = client.text_to_speech.convert(
            text=text,
            voice_id=voice_id,
            model_id=model_id,
            output_format="mp3_44100_128",  # Always get MP3 from ElevenLabs
        )
        
        # Convert generator to bytes
        mp3_audio_bytes = b""
        for chunk in audio_generator:
            if isinstance(chunk, bytes):
                mp3_audio_bytes += chunk
        
        # Convert MP3 to WAV using pydub
        # First, save MP3 to temporary file
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_mp3:
            temp_mp3.write(mp3_audio_bytes)
            temp_mp3_path = temp_mp3.name
        
        try:
            # Load MP3 and convert to WAV
            audio_segment = AudioSegment.from_mp3(temp_mp3_path)
            
            # Make sure filename ends with .wav
            if not filename.endswith('.wav'):
                filename = filename.rsplit('.', 1)[0] + '.wav'
            
            # Export as WAV
            filepath = os.path.join(GENERATED_SPEECH_DIR, filename)
            audio_segment.export(filepath, format="wav")
            
            logger.info(f"TTS audio saved asynchronously as WAV: {filepath}")
            
        finally:
            # Clean up temporary MP3 file
            try:
                os.unlink(temp_mp3_path)
            except Exception:
                pass
        
    except Exception as e:
        logger.error(f"Failed to generate speech: {str(e)}")
        raise

def optimize_recognizer() -> sr.Recognizer:
    """
    Create and optimize speech recognizer for fastest processing
    """
    recognizer = sr.Recognizer()
    
    # Optimized settings for faster recognition
    recognizer.energy_threshold = 200  # Lower threshold for better sensitivity
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.3   # Shorter pause for faster response
    recognizer.operation_timeout = 5   # Timeout for operations
    recognizer.phrase_threshold = 0.1  # Minimum audio length
    recognizer.non_speaking_duration = 0.2  # Faster detection of silence
    
    return recognizer

@router.post("/voice_upload")
async def upload_voice(
    request: Request,
    background_tasks: BackgroundTasks,
    conci_id: str = Query(..., description="The concierge ID for the chat session")
):
    """
    High-performance voice upload with streaming, async saving, and optimized transcription.
    Records exactly 5 seconds of audio and processes in real-time.
    """
    start_time = time.time()
    
    # Validate content type
    content_type = request.headers.get("Content-Type", "").lower()
    if not content_type or content_type not in ["audio/wav", "audio/x-wav"]:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid Content-Type: {content_type}. Expected 'audio/wav'."
        )

    audio_buffer = io.BytesIO()
    total_size = 0
    chunk_count = 0
    
    try:
        logger.info(f"Starting voice upload for conci_id: {conci_id}")
        
        # Stream audio data with optimized chunk processing
        async for chunk in request.stream():
            if chunk:
                audio_buffer.write(chunk)
                total_size += len(chunk)
                chunk_count += 1
                
                # Size limit check (10MB max)
                if total_size > 10 * 1024 * 1024:
                    raise HTTPException(
                        status_code=413, 
                        detail="Audio file too large (max 10MB)"
                    )
        
        receive_time = time.time()
        logger.info(f"Audio received: {total_size} bytes in {chunk_count} chunks, time: {receive_time - start_time:.3f}s")
        
        # Validate audio data
        if total_size == 0:
            raise HTTPException(
                status_code=400, 
                detail="No audio data received"
            )
        
        if total_size < 1000:  # Less than 1KB is likely invalid
            raise HTTPException(
                status_code=400, 
                detail="Audio data too small to be valid"
            )
        
        # Get audio data for async saving
        audio_data = audio_buffer.getvalue()
        
        # Start async audio saving (non-blocking)
        background_tasks.add_task(save_audio_async, audio_data, conci_id)
        
        # Create temporary file for transcription with optimized settings
        audio_buffer.seek(0)
        
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
            temp_path = temp_file.name
            temp_file.write(audio_data)
        
        transcription_start = time.time()
        
        # Optimize speech recognition
        recognizer = optimize_recognizer()
        transcribed_text = None
        
        try:
            # Fast audio file processing
            with sr.AudioFile(temp_path) as source:
                # Quick ambient noise adjustment (0.1 seconds only)
                recognizer.adjust_for_ambient_noise(source, duration=0.1)
                audio = recognizer.record(source)
            
            # Use Google Speech Recognition with optimized parameters
            transcribed_text = recognizer.recognize_google(
                audio,
                language='en-US',
                show_all=False,
                with_confidence=False  # Faster without confidence scores
            )
            
            transcription_time = time.time()
            logger.info(f"Transcription completed: '{transcribed_text}' in {transcription_time - transcription_start:.3f}s")
            
        except sr.UnknownValueError:
            logger.warning("Speech recognition could not understand audio")
            raise HTTPException(
                status_code=400,
                detail="Could not understand the audio. Please speak clearly and try again."
            )
        except sr.RequestError as e:
            logger.error(f"Speech recognition service error: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail=f"Speech recognition service temporarily unavailable: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Unexpected transcription error: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail="Transcription failed due to technical error"
            )
        finally:
            # Clean up temp file immediately
            try:
                os.unlink(temp_path)
            except Exception:
                pass

        # Process chat request with optimized error handling
        chat_start = time.time()
        
        try:
            chat_request = ChatRequest(
                conci_id=conci_id,
                message=transcribed_text.strip()
            )
            
            # Get chat response
            chat_background_tasks = BackgroundTasks()
            chat_response = await chat_endpoint(chat_request, chat_background_tasks)
            
            chat_time = time.time()
            logger.info(f"Chat processing completed in {chat_time - chat_start:.3f}s")
            
            # Extract just the response text for faster transmission
            response_text = chat_response.response if hasattr(chat_response, 'response') else str(chat_response)
            
        except Exception as e:
            logger.error(f"Chat processing error: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail=f"AI processing failed: {str(e)}"
            )
        
        # Generate TTS for the chat response
        tts_start = time.time()
        tts_audio_url = None
        tts_filename = None
        
        try:
            # Check if we have ElevenLabs API key available
            elevenlabs_api_key = "sk_9e8517f7ae13c0a37f0bdd60b62378f30713a52a2ebe7325"
            
            if elevenlabs_api_key and response_text and len(response_text.strip()) > 0:
                # Generate unique filename for TTS (WAV format)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                tts_filename = f"tts_response_{conci_id}_{timestamp}.wav"
                
                # Initialize ElevenLabs client
                client = ElevenLabs(api_key=elevenlabs_api_key)
                
                # Generate speech for the chat response (get MP3 from ElevenLabs)
                audio_generator = client.text_to_speech.convert(
                    text=response_text,
                    voice_id="kdmDKE6EkgrWrrykO9Qt",  # Default voice 
                    model_id="eleven_turbo_v2",
                    output_format="mp3_44100_128",  # Get MP3 from ElevenLabs
                )
                
                # Convert generator to bytes
                mp3_audio_bytes = b""
                for chunk in audio_generator:
                    if isinstance(chunk, bytes):
                        mp3_audio_bytes += chunk
                
                # Convert MP3 to WAV using pydub
                # First, save MP3 to temporary file
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_mp3:
                    temp_mp3.write(mp3_audio_bytes)
                    temp_mp3_path = temp_mp3.name
                
                try:
                    # Load MP3 and convert to WAV
                    audio_segment = AudioSegment.from_mp3(temp_mp3_path)
                    
                    # Force to 16kHz mono 16-bit PCM
                    audio_segment = audio_segment.set_frame_rate(16000).set_channels(1).set_sample_width(2)

                    # Export as WAV
                    tts_filepath = os.path.join(GENERATED_SPEECH_DIR, tts_filename)
                    audio_segment.export(tts_filepath, format="wav")
                    
                    # Construct URL for accessing the generated WAV audio
                    tts_audio_url = f"/voice_upload/generated_speech/{tts_filename}"
                    
                    tts_time = time.time()
                    logger.info(f"TTS generation and MP3->WAV conversion completed in {tts_time - tts_start:.3f}s: {tts_filepath}")
                    
                finally:
                    # Clean up temporary MP3 file
                    try:
                        os.unlink(temp_mp3_path)
                    except Exception:
                        pass
                
            else:
                logger.info("TTS skipped: No ElevenLabs API key or empty response text")
                
        except Exception as e:
            logger.error(f"TTS generation failed (non-blocking): {str(e)}")
            # Don't fail the whole request if TTS fails, just log it
            tts_audio_url = None
            tts_filename = None
        
        total_time = time.time() - start_time
        
        # Return optimized response with TTS URL included
        response_data = {
            "transcribed_text": transcribed_text,
            "chat_response": response_text,
            "conci_id": conci_id,
            "status": "success",
            "processing_time": f"{total_time:.3f}s",
            "tts_audio_url": tts_audio_url,
            "tts_filename": tts_filename
        }
        
        logger.info(f"Total processing time: {total_time:.3f}s for conci_id: {conci_id}")
        
        return JSONResponse(
            content=response_data,
            headers={
                "Cache-Control": "no-cache",
                "Content-Type": "application/json; charset=utf-8"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in voice upload: {str(e)}")
        raise HTTPException(
            status_code=500, 
            detail=f"Unexpected server error: {str(e)}"
        )



@router.post("/tts")
async def text_to_speech(
    request: TTSRequest,
    background_tasks: BackgroundTasks,
    api_key: str = Query(None, description="ElevenLabs API key (optional if set in environment)")
):
    """
    Convert text to speech using ElevenLabs TTS API.
    Saves generated audio to generated_speech folder and returns URL to access it.
    """
    start_time = time.time()
    
    try:
        # Validate text input
        if not request.text or len(request.text.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="Text cannot be empty"
            )
        
        if len(request.text) > 5000:  # Reasonable limit
            raise HTTPException(
                status_code=400,
                detail="Text too long (max 5000 characters)"
            )
        
        # Get API key from request or environment
        elevenlabs_api_key = request.api_key or api_key or os.getenv("ELEVENLABS_API_KEY")
        
        if not elevenlabs_api_key:
            raise HTTPException(
                status_code=400,
                detail="ElevenLabs API key required. Provide via query parameter or environment variable ELEVENLABS_API_KEY"
            )
        
        # Generate unique filename (always WAV now)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # Include milliseconds
        filename = f"tts_{timestamp}.wav"  # Always WAV format
        
        logger.info(f"Starting TTS generation for text: '{request.text[:100]}{'...' if len(request.text) > 100 else ''}'")
        
        # For immediate response, generate speech synchronously first
        try:
            # Initialize ElevenLabs client
            client = ElevenLabs(api_key=elevenlabs_api_key)
            
            # Generate speech (always get MP3 from ElevenLabs, then convert to WAV)
            audio_generator = client.text_to_speech.convert(
                text=request.text,
                voice_id=request.voice_id,
                model_id=request.model_id,
                output_format="mp3_44100_128",  # Always get MP3 from ElevenLabs
            )
            
            # Convert generator to bytes
            mp3_audio_bytes = b""
            for chunk in audio_generator:
                if isinstance(chunk, bytes):
                    mp3_audio_bytes += chunk
            
            # Convert MP3 to WAV using pydub
            # First, save MP3 to temporary file
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_mp3:
                temp_mp3.write(mp3_audio_bytes)
                temp_mp3_path = temp_mp3.name
            
            try:
                # Load MP3 and convert to WAV
                audio_segment = AudioSegment.from_mp3(temp_mp3_path)
                
                # Export as WAV
                filepath = os.path.join(GENERATED_SPEECH_DIR, filename)
                audio_segment.export(filepath, format="wav")
                
                generation_time = time.time() - start_time
                logger.info(f"TTS generation and MP3->WAV conversion completed in {generation_time:.3f}s: {filepath}")
                
                # Construct URL for accessing the generated audio
                audio_url = f"/voice_upload/generated_speech/{filename}"
                
                # Get WAV file size
                wav_file_size = os.path.getsize(filepath)
                
                response_data = {
                    "status": "success",
                    "message": "Speech generated successfully in WAV format",
                    "audio_url": audio_url,
                    "filename": filename,
                    "text": request.text,
                    "voice_id": request.voice_id,
                    "model_id": request.model_id,
                    "output_format": "wav",  # Always WAV now
                    "generation_time": f"{generation_time:.3f}s",
                    "file_size_bytes": wav_file_size
                }
                
            finally:
                # Clean up temporary MP3 file
                try:
                    os.unlink(temp_mp3_path)
                except Exception:
                    pass
            
            return JSONResponse(
                content=response_data,
                headers={
                    "Cache-Control": "no-cache",
                    "Content-Type": "application/json; charset=utf-8"
                }
            )
            
        except Exception as e:
            logger.error(f"TTS generation failed: {str(e)}")
            if "api_key" in str(e).lower():
                raise HTTPException(
                    status_code=401,
                    detail="Invalid ElevenLabs API key"
                )
            elif "voice_id" in str(e).lower():
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid voice_id: {request.voice_id}"
                )
            elif "quota" in str(e).lower() or "limit" in str(e).lower():
                raise HTTPException(
                    status_code=429,
                    detail="ElevenLabs API quota exceeded"
                )
            else:
                raise HTTPException(
                    status_code=500,
                    detail=f"TTS generation failed: {str(e)}"
                )
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in TTS endpoint: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected server error: {str(e)}"
        )

@router.get("/generated_speech/{filename}")
async def serve_generated_audio(filename: str):
    """
    Serve generated audio files from the generated_speech folder
    """
    try:
        # Validate filename to prevent directory traversal
        if not filename or ".." in filename or "/" in filename or "\\" in filename:
            raise HTTPException(
                status_code=400,
                detail="Invalid filename"
            )
        
        filepath = os.path.join(GENERATED_SPEECH_DIR, filename)
        
        # Check if file exists
        if not os.path.exists(filepath):
            raise HTTPException(
                status_code=404,
                detail="Audio file not found"
            )
        
        # Determine media type based on file extension
        if filename.endswith('.mp3'):
            media_type = "audio/mpeg"
        elif filename.endswith('.wav'):
            media_type = "audio/wav"
        else:
            media_type = "audio/octet-stream"
        
        # Return file response
        return FileResponse(
            path=filepath,
            media_type=media_type,
            filename=filename,
            headers={
                "Cache-Control": "public, max-age=3600",  # Cache for 1 hour
                "Accept-Ranges": "bytes"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error serving audio file {filename}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to serve audio file"
        )

@router.get("/tts/status")
async def tts_status():
    """
    Get TTS service status and available information
    """
    try:
        # Check if directories exist
        generated_speech_exists = os.path.exists(GENERATED_SPEECH_DIR)
        
        # Count files in generated_speech directory
        file_count = 0
        total_size = 0
        if generated_speech_exists:
            for filename in os.listdir(GENERATED_SPEECH_DIR):
                filepath = os.path.join(GENERATED_SPEECH_DIR, filename)
                if os.path.isfile(filepath):
                    file_count += 1
                    total_size += os.path.getsize(filepath)
        
        return {
            "status": "active",
            "tts_service": "ElevenLabs",
            "generated_speech_dir": GENERATED_SPEECH_DIR,
            "generated_speech_dir_exists": generated_speech_exists,
            "total_generated_files": file_count,
            "total_storage_bytes": total_size,
            "total_storage_mb": round(total_size / (1024 * 1024), 2),
            "default_voice_id": "JBFqnCBsd6RMkjVDRZzb",
            "default_model": "eleven_multilingual_v2",
            "supported_formats": [
                "mp3_44100_128", "mp3_44100_192", "mp3_44100_320",
                "pcm_16000", "pcm_22050", "pcm_24000", "pcm_44100",
                "ulaw_8000"
            ],
            "timestamp": datetime.now().isoformat()
        }
                        
    except Exception as e:
        logger.error(f"Error getting TTS status: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get TTS status"
        )


    """
    Delete a specific generated audio file
    """
    try:
        # Validate filename
        if not filename or ".." in filename or "/" in filename or "\\" in filename:
            raise HTTPException(
                status_code=400,
                detail="Invalid filename"
            )
        
        filepath = os.path.join(GENERATED_SPEECH_DIR, filename)
        
        # Check if file exists
        if not os.path.exists(filepath):
            raise HTTPException(
                status_code=404,
                detail="Audio file not found"
            )
        
        # Delete the file
        os.unlink(filepath)
        
        logger.info(f"Deleted generated audio file: {filepath}")
        
        return {
            "status": "success",
            "message": f"Audio file '{filename}' deleted successfully",
            "deleted_file": filename,
            "timestamp": datetime.now().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting audio file {filename}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail="Failed to delete audio file"
    )