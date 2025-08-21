import argparse
import wave
import numpy as np
import pyaudio
import speech_recognition as sr
import requests
import pyttsx3
from gtts import gTTS
from playsound import playsound
from openwakeword.model import Model
import tempfile
import edge_tts
import asyncio
import os
import time
import threading
from collections import deque
from elevenlabs.client import ElevenLabs
from elevenlabs import stream
import sys
import dotenv

dotenv.load_dotenv()
client = ElevenLabs(api_key="sk_9e8517f7ae13c0a37f0bdd60b62378f30713a52a2ebe7325")

# Global configuration variables
CONCI_ID = "001"
WAKEWORD_MODEL_PATH = "Hey_konsi.onnx"
VOICE_ID = "kdmDKE6EkgrWrrykO9Qt"
MODEL_ID = "eleven_turbo_v2_5"

def clear_terminal():
    """Clear the terminal screen"""
    os.system('clear' if os.name == 'posix' else 'cls')

def loading_animation(duration=2):
    """Show a spinning loading animation"""
    chars = "|/-\\"
    end_time = time.time() + duration
    i = 0
    while time.time() < end_time:
        print(f"\rStarting your device {chars[i % len(chars)]}", end="", flush=True)
        time.sleep(0.1)
        i += 1
    print("\rStarting your device... Done!")

def configure_device():
    """Configuration phase for the device"""
    global CONCI_ID, WAKEWORD_MODEL_PATH, VOICE_ID, MODEL_ID
    
    clear_terminal()
    
    # Beautiful header
    print("=" * 60)
    print("             WELCOME TO CLI CONFIGURATION")
    print("                  OF CONCI DEVICE")
    print("=" * 60)
    print()
    
    # 1. Conci ID Configuration
    print("1. Conci Device ID Configuration")
    print("-" * 35)
    conci_input = input(f"Enter Conci ID (default: 001): ").strip()
    if conci_input:
        CONCI_ID = conci_input
    print(f"Conci ID set to: {CONCI_ID}")
    print()
    
    # 2. Wakeword Selection
    print("2. Select Wakeword")
    print("-" * 18)
    print("1. Hey Conci")
    print("2. Only 'Conci'")
    print()
    while True:
        wakeword_choice = input("Select wakeword (default: 1): ").strip()
        if not wakeword_choice or wakeword_choice == "1":
            WAKEWORD_MODEL_PATH = "Hey_konsi.onnx"
            print("Wakeword set to: Hey Conci")
            break
        elif wakeword_choice == "2":
            WAKEWORD_MODEL_PATH = "kon_si.onnx"
            print("Wakeword set to: Only 'Conci'")
            break
        else:
            print("Invalid choice. Please enter 1 or 2.")
    print()
    
    # 3. Voice Selection
    print("3. Select Voice for Conci Device")
    print("-" * 33)
    print("1. Alexandra")
    print("2. Kuon")
    print("3. JARVIS")
    print()
    while True:
        voice_choice = input("Select voice (default: 1): ").strip()
        if not voice_choice or voice_choice == "1":
            VOICE_ID = "kdmDKE6EkgrWrrykO9Qt"
            print("Voice set to: Alexandra")
            break
        elif voice_choice == "2":
            VOICE_ID = "B8gJV1IhpuegLxdpXFOE"
            print("Voice set to: Kuon")
            break
        elif voice_choice == "3":
            VOICE_ID = "hzLyDn3IrvrdH83BdqUu"
            print("Voice set to: JARVIS")
            break
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")
    print()
    
    # 4. Model Type Selection
    print("4. Select Model Type")
    print("-" * 20)
    print("1. Balance")
    print("2. Faster")
    print("3. Higher Quality")
    print()
    while True:
        model_choice = input("Select model type (default: 1): ").strip()
        if not model_choice or model_choice == "1":
            MODEL_ID = "eleven_turbo_v2_5"
            print("Model type set to: Balance")
            break
        elif model_choice == "2":
            MODEL_ID = "eleven_flash_v2_5"
            print("Model type set to: Faster")
            break
        elif model_choice == "3":
            MODEL_ID = "eleven_multilingual_v2"
            print("Model type set to: Higher Quality")
            break
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")
    print()
    
    # Loading animation
    loading_animation(2)
    clear_terminal()


# ─── Helpers ───────────────────────────────────────────────────────────────────
def elevan_lab_tts(text):
    audio_stream = client.text_to_speech.stream(
        text=text,
        voice_id=VOICE_ID,
        model_id=MODEL_ID,
    )
    stream(audio_stream)

# initialize TTS engine
async def _speak_edge(text):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
    communicate = edge_tts.Communicate(text, voice="en-US-AriaNeural")
    await communicate.save(tmp.name)
    playsound(tmp.name)
    tmp.close()
    os.unlink(tmp.name)

def speak_text(text: str):
    asyncio.run(_speak_edge(text))

def play_wav_file(path: str, pa: pyaudio.PyAudio):
    CHUNK = 1024
    wf = wave.open(path, 'rb')
    stream = pa.open(
        format=pa.get_format_from_width(wf.getsampwidth()),
        channels=wf.getnchannels(),
        rate=wf.getframerate(),
        output=True
    )
    data = wf.readframes(CHUNK)
    while data:
        stream.write(data)
        data = wf.readframes(CHUNK)
    stream.stop_stream()
    stream.close()

def calculate_rms(audio_data):
    """Calculate RMS (Root Mean Square) of audio data for voice activity detection"""
    return np.sqrt(np.mean(audio_data.astype(np.float64) ** 2))

def is_speech(audio_chunk, threshold=300):
    """Simple voice activity detection based on RMS energy"""
    rms = calculate_rms(audio_chunk)
    return rms > threshold

def create_vertical_waveform(rms_values, width=60, height=8, threshold=300):
    """
    Create a vertical waveform visualization like music players
    """
    if len(rms_values) == 0:
        return ["│" + " " * width + "│"] * height
    
    # Keep only the most recent values that fit the width
    recent_values = rms_values[-width:] if len(rms_values) >= width else rms_values
    
    # Normalize values for visualization
    max_val = max(recent_values) if recent_values else 1
    normalized = [min(val / max_val, 1.0) for val in recent_values]
    
    lines = []
    
    # Create each line of the waveform (top to bottom)
    for line_idx in range(height):
        line = "│"
        threshold_line = (height - line_idx - 1) / height
        
        for val in normalized:
            if val >= threshold_line:
                # Choose character based on intensity
                if val > 0.8:
                    char = "█"  # Full block
                elif val > 0.6:
                    char = "▓"  # Dark shade
                elif val > 0.4:
                    char = "▒"  # Medium shade
                elif val > 0.2:
                    char = "░"  # Light shade
                else:
                    char = "·"  # Dot
                
                # Color based on whether it's speech or noise
                original_rms = val * max_val
                if original_rms > threshold:
                    line += f"\033[32m{char}\033[0m"  # Green for speech
                else:
                    line += f"\033[36m{char}\033[0m"  # Cyan for noise
            else:
                line += " "
        
        # Pad line to full width
        current_width = len([c for c in line if c not in '\033[0123456789;m'])
        padding = width - (current_width - 1)  # -1 for the initial │
        line += " " * padding + "│"
        
        lines.append(line)
    
    return lines

def record_until_silence(pa: pyaudio.PyAudio, 
                        silence_threshold=300, 
                        silence_duration=1.5, 
                        max_record_time=30,
                        initial_timeout=3.0):
    """
    Record audio until silence is detected with vertical waveform visualization
    """
    CHUNK = 1024
    RATE = 16000
    FORMAT = pyaudio.paInt16
    CHANNELS = 1

    stream = pa.open(format=FORMAT, channels=CHANNELS,
                     rate=RATE, input=True,
                     frames_per_buffer=CHUNK)
    
    print("\n🎤 LISTENING... Start speaking now.")
    
    # Waveform display setup
    waveform_height = 8
    waveform_width = 60
    rms_history = deque(maxlen=waveform_width)
    
    # Print initial waveform box
    print("┌" + "─" * waveform_width + "┐")
    for _ in range(waveform_height):
        print("│" + " " * waveform_width + "│")
    print("└" + "─" * waveform_width + "┘")
    
    frames = []
    silence_chunks = 0
    chunks_per_second = RATE // CHUNK
    silence_chunks_needed = int(silence_duration * chunks_per_second)
    max_chunks = int(max_record_time * chunks_per_second)
    initial_timeout_chunks = int(initial_timeout * chunks_per_second)
    
    speech_detected = False
    chunk_count = 0
    
    try:
        while chunk_count < max_chunks:
            data = stream.read(CHUNK)
            audio_chunk = np.frombuffer(data, dtype=np.int16)
            frames.append(data)
            chunk_count += 1
            
            # Calculate RMS for this chunk
            rms = calculate_rms(audio_chunk)
            rms_history.append(rms)
            
            # Check if this chunk contains speech
            if is_speech(audio_chunk, silence_threshold):
                speech_detected = True
                silence_chunks = 0
                status = "  SPEAKING"
                status_color = "\033[32m"  # Green
            else:
                if speech_detected:
                    silence_chunks += 1
                    status = "* SILENCE"
                    status_color = "\033[33m"  # Yellow
                else:
                    status = " WAITING"
                    status_color = "\033[36m"  # Cyan
                
                # If we haven't detected speech yet and initial timeout reached
                if not speech_detected and chunk_count >= initial_timeout_chunks:
                    status = "  TIMEOUT"
                    status_color = "\033[31m"  # Red
                    break
                
                # If we detected speech and now have enough silence, stop recording
                if speech_detected and silence_chunks >= silence_chunks_needed:
                    status = " COMPLETE"
                    status_color = "\033[32m"  # Green
                    break
            
            # Create vertical waveform
            waveform_lines = create_vertical_waveform(list(rms_history), waveform_width, waveform_height, silence_threshold)
            
            # Move cursor up to redraw waveform
            print(f"\033[{waveform_height + 3}A", end="")  # Move up
            
            # Clear and redraw waveform
            print("┌" + "─" * waveform_width + "┐")
            for line in waveform_lines:
                print(line)
            print("└" + "─" * waveform_width + "┘")
            
            # Status line
            rms_display = f"RMS: {rms:4.0f}"
            time_display = f"Time: {chunk_count/chunks_per_second:.1f}s"
            status_line = f"{status_color}{status}\033[0m | {rms_display} | {time_display}"
            print(status_line)
            
            # Small delay to prevent too rapid updates
            time.sleep(0.05)
        
        if chunk_count >= max_chunks:
            print(f"\n Maximum recording time reached.")
            
    finally:
        stream.stop_stream()
        stream.close()
    
    if not frames:
        return None
    
    # Save debug recording
    with wave.open("last_recording.wav", "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(pa.get_sample_size(FORMAT))
        wf.setframerate(RATE)
        wf.writeframes(b"".join(frames))
    
    # Traditional transcription
    audio_data = sr.AudioData(b"".join(frames), RATE, 2)
    recognizer = sr.Recognizer()
    
    try:
        print("  Transcribing...")
        text = recognizer.recognize_google(audio_data)
        print(f"\n  You said: {text}\n")
        return text
    except sr.UnknownValueError:
        print(" Could not understand audio.\n")
        # play_wav_file(args.end_audio_path, pa)

    except sr.RequestError as e:
        print(f"❌ STT failed: {e}\n")
    
    return None

def auto_calibrate_threshold(pa: pyaudio.PyAudio, duration=2.0):
    """
    Auto-calibrate the silence threshold based on ambient noise
    """
    CHUNK = 1024
    RATE = 16000
    FORMAT = pyaudio.paInt16
    CHANNELS = 1
    
    stream = pa.open(format=FORMAT, channels=CHANNELS,
                     rate=RATE, input=True,
                     frames_per_buffer=CHUNK)
    
    print("🔧 Calibrating microphone... Please stay quiet for 2 seconds.")
    
    # Waveform display during calibration
    waveform_height = 6
    waveform_width = 50
    rms_history = deque(maxlen=waveform_width)
    
    print("┌" + "─" * waveform_width + "┐")
    for _ in range(waveform_height):
        print("│" + " " * waveform_width + "│")
    print("└" + "─" * waveform_width + "┘")
    
    samples = []
    chunks_needed = int(duration * RATE / CHUNK)
    
    for i in range(chunks_needed):
        data = stream.read(CHUNK)
        audio_chunk = np.frombuffer(data, dtype=np.int16)
        rms = calculate_rms(audio_chunk)
        samples.append(rms)
        rms_history.append(rms)
        
        # Create waveform
        waveform_lines = create_vertical_waveform(list(rms_history), waveform_width, waveform_height, 200)
        
        # Move cursor up to redraw
        print(f"\033[{waveform_height + 3}A", end="")
        
        # Redraw waveform
        print("┌" + "─" * waveform_width + "┐")
        for line in waveform_lines:
            print(line)
        print("└" + "─" * waveform_width + "┘")
        
        # Progress info
        progress = (i + 1) / chunks_needed
        print(f" Calibrating... {progress*100:3.0f}% | RMS: {rms:4.0f} | Avg: {np.mean(samples):4.0f}")
    
    stream.stop_stream()
    stream.close()
    
    avg_noise = np.mean(samples)
    # Set threshold to be 3x the average noise level
    threshold = max(avg_noise * 3, 200)  # Minimum threshold of 200
    
    print(f"\n Calibration complete!")
    print(f"  Average noise level: {avg_noise:.1f}")
    print(f"  Speech threshold: {threshold:.1f}")
    
    return threshold

def query_conci(conci_id: str, message: str):
    url = "https://ef7ab67679de.ngrok-free.app/api/v1/chat"
    payload = {"conci_id": conci_id, "message": message}
    try:
        resp = requests.post(url, json=payload, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        return data.get("response"), data.get("audio_url")
    except Exception:
        apology = ("Our Server is under maintenance, So I can't function at my full potential. "
                   "Apologies for the inconvenience.")
        print(f"\n {apology}\n")
        speak_text(apology)
        return None, None

# ─── Argument Parser ──────────────────────────────────────────────────────────

parser = argparse.ArgumentParser()
parser.add_argument("--chunk_size",       type=int, default=1280)
parser.add_argument("--model_path",       type=str, default=None)  # Will be set from configuration
parser.add_argument("--start_audio_path", type=str, default="audio/activation_beep_end.wav")
parser.add_argument("--end_audio_path",   type=str, default="audio/activation_sci_if_end.wav")
parser.add_argument("--silence_threshold", type=float, default=None, help="Voice activity threshold (auto-calibrated if not provided)")
parser.add_argument("--silence_duration", type=float, default=1.5, help="Duration of silence to stop recording (seconds)")
parser.add_argument("--max_record_time",  type=int, default=30, help="Maximum recording time (seconds)")
parser.add_argument("--initial_timeout",  type=float, default=2.0, help="Time to wait for user to start speaking (seconds)")
args = parser.parse_args()

# ─── Configuration Phase ─────────────────────────────────────────────────────

# Run configuration at startup
configure_device()

# Set model path from configuration
args.model_path = WAKEWORD_MODEL_PATH

# ─── Audio & Model Setup ─────────────────────────────────────────────────────

pa = pyaudio.PyAudio()
mic = pa.open(format=pyaudio.paInt16, channels=1, rate=16000,
              input=True, frames_per_buffer=args.chunk_size)

oww = Model(wakeword_model_paths=[args.model_path]) 

# Auto-calibrate silence threshold if not provided
if args.silence_threshold is None:
    silence_threshold = auto_calibrate_threshold(pa)
else:
    silence_threshold = args.silence_threshold

# ─── Static Header ────────────────────────────────────────────────────────────

print("\n" + "=" * 60)
print("   VOICE ASSISTANT WITH VERTICAL WAVEFORM")
print("=" * 60)
print("Model Name         | Score | Status")
print("-" * 42)

# ─── State Machine ────────────────────────────────────────────────────────────

STATE_IDLE   = 0
STATE_SPEAK  = 1
STATE_CONVERSATION = 2  # New state for continuous conversation
state = STATE_IDLE

try:
    while True:
        if state == STATE_IDLE:
            buf = np.frombuffer(mic.read(args.chunk_size), dtype=np.int16)
            oww.predict(buf)

            # single‐model display
            name, scores = next(iter(oww.prediction_buffer.items()))
            if name == 'Hey_konsi':
                displayName = 'Hey Conci'
            elif name == 'kon_si':
                displayName =  'Just -> Conci'
            else:
                displayName = name
            score = scores[-1]
            status = " Wakeword Detected!" if score > 0.5 else " Listening..."
            print(f"\r {displayName}         |{score:5.4f} | {status}", end="")

            if score > 0.5:
                state = STATE_SPEAK

        elif state == STATE_SPEAK or state == STATE_CONVERSATION:
            print()  # newline
            
            # 1) Beep for wake word activation
            play_wav_file(args.start_audio_path, pa)
            
            # 2) Capture & STT with vertical waveform visualization
            text = record_until_silence(
                pa=pa,
                silence_threshold=silence_threshold,
                silence_duration=args.silence_duration,
                max_record_time=args.max_record_time,
                initial_timeout=args.initial_timeout
            )
            
            # 3) Play beep after successful voice capture (improvement #1)
            if text:
                print(" Input captured! Processing...")
                # play_wav_file(args.end_audio_path, pa)
                
                # 4) POST to concierge API
                print(" Sending to AI...")
                ai_resp, audio_url = query_conci("001", text)
                if ai_resp:
                    print(f"\n AI: {ai_resp}\n")
                    # speak_text(ai_resp)
                    elevan_lab_tts(ai_resp)

                    # if audio_url:
                    #  # download and play
                    #     try:
                    #         r = requests.get(audio_url, timeout=20)
                    #         with open("ai_response.wav", "wb") as f:
                    #          f.write(r.content)
                    #          play_wav_file("ai_response.wav", pa)
                    #     except Exception as e:
                    #           print(f"❌ Could not fetch/play audio_url: {e}")

                    
                    # Check if AI response ends with "?" for continuous conversation (improvement #2)
                    if ai_resp.strip().endswith('?') or ai_resp.strip().endswith('？'):# for japanese
                        print(" AI asked a question, continuing conversation...")
                        state = STATE_CONVERSATION
                        continue  # Skip the reset and stay in conversation mode
                        
                        
            # 4) clear buffers & redraw (only if not continuing conversation)
            for buf in oww.prediction_buffer.values():
                buf.clear()
            print("\n" + "=" * 60)
            print("Model Name         | Score | Status")
            print("-" * 42)
            state = STATE_IDLE

except KeyboardInterrupt:
    print("\n\n Goodbye!")
    mic.close()
    pa.terminate()
    sys.exit(0)