# Text-to-Speech (TTS) Service Documentation

This document describes the new Text-to-Speech functionality added to the voice upload service using ElevenLabs API.

## Features

- Convert text to speech using ElevenLabs TTS API
- Support for multiple voice IDs and models
- Multiple audio output formats (MP3, PCM, μ-law)
- Automatic file management with unique timestamps
- RESTful endpoints for TTS generation and audio serving
- Comprehensive error handling and validation

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Set API Key

Set your ElevenLabs API key in one of these ways:

**Environment Variable (Recommended):**
```bash
export ELEVENLABS_API_KEY="your_api_key_here"
```

**Or pass it directly in requests (see usage examples below)**

## API Endpoints

### 1. Generate Speech (`POST /voice_upload/tts`)

Convert text to speech and save the audio file.

**Request Body:**
```json
{
    "text": "Hello, this is a test message",
    "voice_id": "JBFqnCBsd6RMkjVDRZzb",
    "model_id": "eleven_multilingual_v2",
    "output_format": "mp3_44100_128",
    "api_key": "optional_override_api_key"
}
```

**Response:**
```json
{
    "status": "success",
    "message": "Speech generated successfully",
    "audio_url": "/voice_upload/generated_speech/tts_20250108_143025_123.mp3",
    "filename": "tts_20250108_143025_123.mp3",
    "text": "Hello, this is a test message",
    "voice_id": "JBFqnCBsd6RMkjVDRZzb",
    "model_id": "eleven_multilingual_v2",
    "output_format": "mp3_44100_128",
    "generation_time": "2.145s",
    "file_size_bytes": 45678
}
```

### 2. Serve Generated Audio (`GET /voice_upload/generated_speech/{filename}`)

Access generated audio files directly.

**Example:**
```
GET /voice_upload/generated_speech/tts_20250108_143025_123.mp3
```

**Response:** Audio file with appropriate Content-Type headers

### 3. TTS Service Status (`GET /voice_upload/tts/status`)

Get information about the TTS service and storage.

**Response:**
```json
{
    "status": "active",
    "tts_service": "ElevenLabs",
    "generated_speech_dir": "generated_speech",
    "generated_speech_dir_exists": true,
    "total_generated_files": 15,
    "total_storage_bytes": 2048576,
    "total_storage_mb": 1.95,
    "default_voice_id": "JBFqnCBsd6RMkjVDRZzb",
    "default_model": "eleven_multilingual_v2",
    "supported_formats": [
        "mp3_44100_128", "mp3_44100_192", "mp3_44100_320",
        "pcm_16000", "pcm_22050", "pcm_24000", "pcm_44100",
        "ulaw_8000"
    ],
    "timestamp": "2025-01-08T14:30:25.123456"
}
```

### 4. Delete Generated Audio (`DELETE /voice_upload/generated_speech/{filename}`)

Delete a specific generated audio file.

**Response:**
```json
{
    "status": "success",
    "message": "Audio file 'tts_20250108_143025_123.mp3' deleted successfully",
    "deleted_file": "tts_20250108_143025_123.mp3",
    "timestamp": "2025-01-08T14:35:10.987654"
}
```

## Usage Examples

### Python Requests

```python
import requests
import json

# Generate speech
tts_data = {
    "text": "Hello, welcome to our TTS service!",
    "voice_id": "JBFqnCBsd6RMkjVDRZzb",
    "model_id": "eleven_multilingual_v2",
    "output_format": "mp3_44100_128"
}

response = requests.post(
    "http://localhost:8000/voice_upload/tts",
    json=tts_data,
    params={"api_key": "your_elevenlabs_api_key"}  # Optional if set in environment
)

if response.status_code == 200:
    result = response.json()
    audio_url = result["audio_url"]
    print(f"Speech generated successfully: {audio_url}")
    
    # Download the audio file
    audio_response = requests.get(f"http://localhost:8000{audio_url}")
    with open("generated_speech.mp3", "wb") as f:
        f.write(audio_response.content)
else:
    print(f"Error: {response.json()}")
```

### cURL

```bash
# Generate speech
curl -X POST "http://localhost:8000/voice_upload/tts?api_key=your_api_key" \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Hello, this is a test message",
    "voice_id": "JBFqnCBsd6RMkjVDRZzb",
    "model_id": "eleven_multilingual_v2",
    "output_format": "mp3_44100_128"
  }'

# Download generated audio
curl -O "http://localhost:8000/voice_upload/generated_speech/tts_20250108_143025_123.mp3"

# Check TTS status
curl "http://localhost:8000/voice_upload/tts/status"
```

### JavaScript/Fetch

```javascript
// Generate speech
const ttsRequest = {
    text: "Hello, welcome to our TTS service!",
    voice_id: "JBFqnCBsd6RMkjVDRZzb",
    model_id: "eleven_multilingual_v2",
    output_format: "mp3_44100_128"
};

fetch('/voice_upload/tts?api_key=your_api_key', {
    method: 'POST',
    headers: {
        'Content-Type': 'application/json',
    },
    body: JSON.stringify(ttsRequest)
})
.then(response => response.json())
.then(data => {
    if (data.status === 'success') {
        console.log('Speech generated:', data.audio_url);
        
        // Play the audio
        const audio = new Audio(data.audio_url);
        audio.play();
    }
})
.catch(error => console.error('Error:', error));
```

## Configuration Options

### Voice IDs
- `JBFqnCBsd6RMkjVDRZzb` - Default voice (George)
- Use ElevenLabs dashboard to find more voice IDs

### Models
- `eleven_multilingual_v2` - Best stability and language support (default)
- `eleven_flash_v2_5` - Ultra-low latency
- `eleven_turbo_v2_5` - Good balance of quality and speed

### Output Formats
- **MP3**: `mp3_44100_128`, `mp3_44100_192`, `mp3_44100_320`
- **PCM**: `pcm_16000`, `pcm_22050`, `pcm_24000`, `pcm_44100`
- **μ-law**: `ulaw_8000`

## Error Handling

The service provides detailed error responses:

- **400 Bad Request**: Invalid input (empty text, invalid voice_id, etc.)
- **401 Unauthorized**: Invalid ElevenLabs API key
- **404 Not Found**: Audio file not found
- **429 Too Many Requests**: ElevenLabs API quota exceeded
- **500 Internal Server Error**: Server or TTS generation error

## File Management

- Generated files are stored in the `generated_speech/` directory
- Files are named with timestamp: `tts_YYYYMMDD_HHMMSS_fff.ext`
- Files can be accessed via the `/voice_upload/generated_speech/{filename}` endpoint
- Files can be deleted using the DELETE endpoint
- Audio files are cached for 1 hour for better performance

## Security Features

- Filename validation to prevent directory traversal attacks
- Text length validation (max 5000 characters)
- API key validation
- Comprehensive error logging

## Integration with Existing Voice Upload

The TTS service is fully integrated with the existing voice upload functionality:
- Same router (`/voice_upload/`)
- Consistent logging and error handling
- Compatible with existing infrastructure
- Can be used alongside speech-to-text features

## Dependencies

- `elevenlabs==2.9.1` - ElevenLabs Python SDK
- `aiofiles==24.1.0` - Async file operations
- `fastapi` - Web framework
- `pydantic` - Data validation

## Support

For issues or questions:
1. Check the TTS status endpoint for service health
2. Verify your ElevenLabs API key and quota
3. Check the application logs for detailed error information
4. Ensure all dependencies are installed correctly 