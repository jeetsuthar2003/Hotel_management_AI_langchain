from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, HTTPException
from fastapi import BackgroundTasks
from fastapi.responses import JSONResponse
import asyncio
import os
import time
import logging
from datetime import datetime
from typing import Optional
import json

import numpy as np
import speech_recognition as sr
from openwakeword.model import Model as WakewordModel
from elevenlabs import ElevenLabs

from app.api.v1.chat import chat_endpoint, ChatRequest

router = APIRouter(prefix="/voice_ws", tags=["voice_ws"])

logger = logging.getLogger(__name__)


def _optimize_recognizer() -> sr.Recognizer:
    recognizer = sr.Recognizer()
    recognizer.energy_threshold = 200
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.3
    recognizer.operation_timeout = 5
    recognizer.phrase_threshold = 0.1
    recognizer.non_speaking_duration = 0.2
    return recognizer


async def _ws_safe_send_text(websocket: WebSocket, data: str, log_hint: str = "") -> bool:
    try:
        await websocket.send_text(data)
        return True
    except WebSocketDisconnect:
        logger.info(f"[WS] Client disconnected while sending text: {log_hint}")
        return False
    except Exception:
        logger.exception(f"[WS] Failed sending text: {log_hint}")
        return False


async def _ws_safe_send_bytes(websocket: WebSocket, data: bytes, log_hint: str = "") -> bool:
    try:
        await websocket.send_bytes(data)
        return True
    except WebSocketDisconnect:
        logger.info(f"[WS] Client disconnected while sending bytes: {log_hint}")
        return False
    except Exception:
        logger.exception(f"[WS] Failed sending bytes: {log_hint}")
        return False


@router.websocket("/voice_websocket")
async def voice_websocket(
    websocket: WebSocket,
    conci_id: Optional[str] = Query(None),
    wakeword_model: Optional[str] = Query("wakeword_models/Hey_konsi.onnx"),
):
    """
    WebSocket endpoint that accepts raw PCM16 mono 16kHz audio frames from ESP32,
    performs wakeword detection server-side, then captures ~7s audio, transcribes,
    calls chat endpoint, and streams back TTS audio as raw PCM16 16kHz.

    Protocol:
    - Client connects with query `conci_id`.
    - Client SHOULD send an initial text JSON handshake (optional):
        {"type":"handshake","conci_id":"001","sample_rate":16000,"sample_bits":16}
    - Client sends audio frames as binary (PCM16 mono 16kHz little-endian).
    - Server sends control messages as JSON text frames:
        {"type":"wakeword_detected"}
        {"type":"tts_start"}
        {"type":"tts_end"}
    - Server streams TTS audio as binary frames (PCM16 16kHz).
    """
    await websocket.accept()
    logger.info("[WS] Connection accepted. Client starting handshake...")

    client_info = {
        "conci_id": conci_id,
        "sample_rate": 16000,
        "sample_bits": 16,
    }

    # Resolve model path robustly
    def resolve_model_path(path_str: str) -> Optional[str]:
        candidates = []
        candidates.append(path_str)
        candidates.append(os.path.join(os.getcwd(), path_str))
        here = os.path.dirname(__file__)
        candidates.append(os.path.normpath(os.path.join(here, "../../../", path_str)))
        candidates.append(os.path.normpath(os.path.join(here, "../../../wakeword_models/Hey_konsi.onnx")))
        for p in candidates:
            if p and os.path.exists(p):
                return p
        return None

    resolved_model_path = resolve_model_path(wakeword_model or "")
    logger.info(f"[WS] Requested wakeword model: {wakeword_model}")
    logger.info(f"[WS] CWD: {os.getcwd()} | __file__: {__file__}")
    if not resolved_model_path:
        err_msg = f"Wakeword model not found. Tried several locations for: {wakeword_model}"
        logger.error(f"[WS] {err_msg}")
        await _ws_safe_send_text(websocket, json.dumps({"type": "error", "message": err_msg}), "model_not_found")
        await websocket.close()
        return
    logger.info(f"[WS] Using wakeword model path: {resolved_model_path}")

    # Load wakeword model
    try:
        oww = WakewordModel(wakeword_model_paths=[resolved_model_path])
        if not await _ws_safe_send_text(websocket, json.dumps({"type": "server_ready", "model": os.path.basename(resolved_model_path)}), "server_ready"):
            return
        logger.info("[WS] Wakeword model loaded successfully")
    except Exception as e:
        logger.exception("[WS] Failed to load wakeword model")
        await _ws_safe_send_text(websocket, JSONResponse(content={"error": f"Failed to load wakeword model: {e}"}).body.decode(), "model_load_error")
        await websocket.close()
        return

    recognizer = _optimize_recognizer()

    # State
    wakeword_threshold = 0.7  # Increased threshold to reduce false positives
    detected = False
    capture_after_detection_seconds = 7.0
    post_detection_buffer: bytearray = bytearray()
    detection_time: Optional[float] = None
    consecutive_low_scores = 0  # Track low scores to reset state
    tts_end_time: Optional[float] = None  # Track when TTS ended
    cooldown_after_tts = 3.0  # 3 second cooldown after TTS to prevent false triggers

    # Helper to reset for next interaction
    def reset_state():
        nonlocal detected, post_detection_buffer, detection_time, consecutive_low_scores, tts_end_time
        detected = False
        post_detection_buffer = bytearray()
        detection_time = None
        consecutive_low_scores = 0
        # Don't reset tts_end_time here - it's used for cooldown

    reset_state()

    # Track last partial for smoothing
    last_score = 0.0
    frames_since_log = 0

    try:
        while True:
            try:
                message = await websocket.receive()
            except WebSocketDisconnect:
                logger.info("[WS] Client disconnected.")
                break
            except RuntimeError as re:
                # Starlette raises RuntimeError after a disconnect has been processed
                msg = str(re)
                if 'Cannot call "receive" once a disconnect message has been received.' in msg:
                    logger.info("[WS] Receive called after disconnect; exiting loop cleanly.")
                    break
                else:
                    logger.exception("[WS] RuntimeError in receive")
                    break

            if "text" in message and message["text"] is not None:
                # Basic JSON protocol without strict parsing (tiny control messages)
                text = message["text"]
                logger.debug(f"[WS] Text message received: {text[:200]}")
                if "handshake" in text:
                    # very simple parse to keep deps minimal server-side
                    # Example: {"type":"handshake","conci_id":"001","sample_rate":16000,"sample_bits":16}
                    try:
                        data = json.loads(text)
                        if isinstance(data, dict):
                            client_info["conci_id"] = data.get("conci_id", client_info["conci_id"]) or client_info["conci_id"]
                            client_info["sample_rate"] = int(data.get("sample_rate", client_info["sample_rate"]))
                            client_info["sample_bits"] = int(data.get("sample_bits", client_info["sample_bits"]))
                            logger.info(f"[WS] Handshake parsed. conci_id={client_info['conci_id']} sr={client_info['sample_rate']} bits={client_info['sample_bits']}")
                    except Exception:
                        logger.exception("[WS] Failed to parse handshake JSON")
                continue

            if "bytes" in message and message["bytes"] is not None:
                audio_bytes: bytes = message["bytes"]
                if not audio_bytes:
                    continue

                # Periodic log of incoming audio sizes
                frames_since_log += 1
                if frames_since_log >= 200:
                    logger.info(f"[WS] Received audio chunk bytes={len(audio_bytes)} detected={detected} last_score={last_score:.4f}")
                    frames_since_log = 0

                if not detected:
                    # Check if we're in cooldown period after TTS
                    current_time = time.time()
                    if tts_end_time and (current_time - tts_end_time) < cooldown_after_tts:
                        # Still in cooldown, skip wakeword detection but clear buffers
                        frames_since_log += 1  # Count this frame
                        if frames_since_log >= 200:
                            logger.info(f"[WS] In TTS cooldown period, skipping wakeword detection for {cooldown_after_tts - (current_time - tts_end_time):.1f}s more")
                            frames_since_log = 0
                        # Clear prediction buffer during cooldown
                        for buf in oww.prediction_buffer.values():
                            buf.clear()
                        continue
                    
                    # Feed wakeword model
                    # Convert to numpy int16
                    try:
                        pcm = np.frombuffer(audio_bytes, dtype=np.int16)
                    except Exception:
                        logger.exception("[WS] Failed to parse PCM16 from incoming bytes")
                        continue
                    # Predict; model expects 16k mono
                    try:
                        oww.predict(pcm)
                        # Get last score for the single model we loaded
                        name, scores = next(iter(oww.prediction_buffer.items()))
                        last_score = float(scores[-1]) if len(scores) > 0 else 0.0
                        
                        if last_score < 0.1:
                            consecutive_low_scores += 1
                        else:
                            consecutive_low_scores = 0
                            
                        if last_score > 0.3:
                            logger.debug(f"[WS] Wakeword score rising: {last_score:.4f}")
                            
                        # Require sustained high confidence for detection
                        if last_score > wakeword_threshold:
                            detected = True
                            detection_time = time.time()
                            # Clear prediction buffer to avoid re-triggering
                            for buf in oww.prediction_buffer.values():
                                buf.clear()
                            # Notify device that wakeword has been detected
                            if not await _ws_safe_send_text(websocket, '{"type":"wakeword_detected"}', "wakeword_detected"):
                                return
                            logger.info(f"[WS] Wakeword detected with score {last_score:.4f}. Starting capture for transcription...")
                    except Exception:
                        # If wakeword predict fails, skip
                        logger.exception("[WS] Wakeword prediction failed")

                else:
                    # After detection: collect ~7s of audio
                    post_detection_buffer.extend(audio_bytes)
                    if detection_time and (time.time() - detection_time) >= capture_after_detection_seconds:
                        # Run STT
                        transcribed_text = None
                        try:
                            audio_data = sr.AudioData(bytes(post_detection_buffer), client_info["sample_rate"], 2)
                            transcribed_text = recognizer.recognize_google(
                                audio_data,
                                language='en-US',
                                show_all=False,
                                with_confidence=False,
                            )
                            logger.info(f"[WS] Transcription done: '{transcribed_text}'")
                        except sr.UnknownValueError:
                            transcribed_text = None
                            logger.warning("[WS] STT could not understand audio")
                        except Exception:
                            transcribed_text = None
                            logger.exception("[WS] STT failed unexpectedly")

                        response_text = ""
                        if transcribed_text and transcribed_text.strip():
                            try:
                                chat_req = ChatRequest(conci_id=(client_info["conci_id"] or "001"), message=transcribed_text.strip())
                                # Background tasks aren't needed here for a direct call
                                logger.info("[WS] Calling chat endpoint...")
                                chat_resp = await chat_endpoint(chat_req, BackgroundTasks())
                                response_text = getattr(chat_resp, "response", str(chat_resp))
                                logger.info(f"[WS] Chat response: '{response_text[:120]}{'...' if len(response_text) > 120 else ''}'")
                            except Exception as e:
                                response_text = ""
                                logger.exception("[WS] Chat endpoint failed")

                        # TTS streaming back to device if we have a response
                        if response_text:
                            try:
                                eleven_api_key = os.getenv("ELEVENLABS_API_KEY") or "sk_e7b62dd34697705be09ab12078dc05fe5345ebab120d88a3"
                                client = ElevenLabs(api_key=eleven_api_key)

                                # Request raw PCM 16k output for direct playback
                                audio_generator = client.text_to_speech.convert(
                                    text=response_text,
                                    voice_id="kdmDKE6EkgrWrrykO9Qt",
                                    model_id="eleven_turbo_v2",
                                    output_format="pcm_16000",
                                )

                                if not await _ws_safe_send_text(websocket, '{"type":"tts_start"}', "tts_start"):
                                    return
                                tts_bytes = 0
                                chunk_count = 0
                                for chunk in audio_generator:
                                    if isinstance(chunk, bytes) and chunk:
                                        # Send in 2KB chunks for better throughput
                                        chunk_size = 2048
                                        for i in range(0, len(chunk), chunk_size):
                                            sub_chunk = chunk[i:i+chunk_size]
                                            if not await _ws_safe_send_bytes(websocket, sub_chunk, "tts_chunk"):
                                                return
                                            tts_bytes += len(sub_chunk)
                                            chunk_count += 1
                                            # Light throttling every 20 chunks
                                            if chunk_count % 20 == 0:
                                                await asyncio.sleep(0.005)
                                            else:
                                                await asyncio.sleep(0)
                                if not await _ws_safe_send_text(websocket, '{"type":"tts_end"}', "tts_end"):
                                    return
                                # Mark TTS end time for cooldown period
                                tts_end_time = time.time()
                                logger.info(f"[WS] TTS stream complete. Bytes sent={tts_bytes} in {chunk_count} chunks. Starting {cooldown_after_tts}s cooldown.")
                            except Exception:
                                # If TTS fails, just ignore for now
                                logger.exception("[WS] TTS generation/streaming failed")

                        # Reset state for next interaction
                        reset_state()

            # Tiny yield to avoid tight loop
            await asyncio.sleep(0)

    except WebSocketDisconnect:
        logger.info("[WS] WebSocketDisconnect caught - closing handler")
    except RuntimeError as re:
        msg = str(re)
        if 'Cannot call "receive" once a disconnect message has been received.' in msg:
            logger.info("[WS] RuntimeError after disconnect; handler exiting.")
        else:
            logger.exception("[WS] RuntimeError in handler")
    except Exception as e:
        # Best-effort error
        try:
            logger.exception("[WS] Unexpected server error in WS handler")
            await _ws_safe_send_text(websocket, json.dumps({"type": "error", "message": str(e)}), "unexpected_error")
        except Exception:
            pass
        finally:
            try:
                await websocket.close()
            except Exception:
                pass


