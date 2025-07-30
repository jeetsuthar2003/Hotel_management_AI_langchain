# Pinecone RAG Service with Integrated Embeddings

This directory contains tests and examples for the Pinecone RAG (Retrieval-Augmented Generation) service using Pinecone's integrated embedding feature.

## Files

- `test_pinecone_raw_upsert.py` - Comprehensive test suite for the Pinecone service
- `example_usage.py` - Example script demonstrating how to use the service
- `__init__.py` - Package initialization file

## What's New: Integrated Embeddings

This service now uses **Pinecone's integrated embedding feature** with the `llama-text-embed-v2` model:

✅ **No external embedding model required** - Pinecone handles everything  
✅ **Automatic embedding generation** - Both for upsert and search operations  
✅ **Optimized performance** - Lower latency with fewer API calls  
✅ **Consistent embeddings** - Same model used across all operations  
✅ **Simplified architecture** - No need to manage Google AI or other embedding APIs  

## Setup

1. Install dependencies:
```bash
cd test
pip install -r requirement.txt
```

2. Make sure your Pinecone credentials are properly set in `app/config/settings.py`:
```python
PINECONE_API_KEY = "your_api_key"
PINECONE_ENVIRONMENT = "your_environment"  # e.g., "us-east-1"
PINECONE_URL = "your_index_url"

# Note: GOOGLE_AI_API_KEY is no longer needed!
```

## Running Tests

### Unit Tests (with mocking)
```bash
# Run all tests
pytest tests/test_pinecone_raw_upsert.py -v

# Run specific test
pytest tests/test_pinecone_raw_upsert.py::TestPineconeRawUpsertService::test_upsert_raw_text_success -v

# Run with coverage
pytest tests/test_pinecone_raw_upsert.py --cov=app.services.pinecone_raw_upsert
```

### Integration Tests (requires real Pinecone connection)
```bash
# Run integration tests (requires actual credentials)
pytest tests/test_pinecone_raw_upsert.py -m integration -v
```

## Example Usage

Run the example script to see the service in action:
```bash
python tests/example_usage.py
```

## Service Features

The `PineconeRawUpsertService` provides:

### Core Methods

1. **`upsert_raw_text(raw_text: str, hotel_id: str)`**
   - Chunks text to stay under 300 words per chunk
   - **Automatically generates embeddings** using Pinecone's llama-text-embed-v2 model
   - Stores in Pinecone with hotel_id metadata
   - Returns success status and processing details

2. **`search_similar_text(query: str, hotel_id: str = None, top_k: int = 5)`**
   - **Automatically embeds query text** using the same llama-text-embed-v2 model
   - Searches for semantically similar text chunks
   - Optional filtering by hotel_id
   - Returns ranked results with scores and metadata

3. **`get_index_stats()`**
   - Returns Pinecone index statistics
   - Useful for monitoring index size and health

### Key Features

- **Integrated embeddings**: Uses Pinecone's hosted llama-text-embed-v2 model (1024 dimensions)
- **Automatic chunking**: Splits large text into chunks under 300 words
- **Smart splitting**: Uses recursive character splitting with overlap for context preservation
- **Metadata preservation**: Each chunk includes hotel_id, word count, and chunk index
- **Error handling**: Comprehensive error handling with detailed logging
- **Unique IDs**: Generates unique IDs for each chunk using content hash
- **Batch processing**: Handles large datasets with automatic batching (96 records per batch)
- **Async support**: Fully async implementation for better performance

## Test Coverage

The test suite covers:

- ✅ Text chunking and word counting
- ✅ Chunk ID generation
- ✅ Successful text upserting with integrated embeddings
- ✅ Input validation (empty text, empty hotel_id)
- ✅ Similarity search with automatic query embedding
- ✅ Index statistics retrieval
- ✅ Error handling (Pinecone API errors)
- ✅ Long chunk filtering
- ✅ Batch processing for large datasets
- ✅ Cross-hotel search (no filter)
- ✅ Integration tests (optional)

## Usage in Your Application

```python
from app.services.pinecone_raw_upsert import PineconeRawUpsertService

# Initialize service (no embedding model configuration needed!)
service = PineconeRawUpsertService()

# Upsert hotel information (embeddings generated automatically)
result = await service.upsert_raw_text(
    raw_text="Your hotel information here...",
    hotel_id="hotel_123"
)

# Search for similar content (query embedded automatically)
search_result = await service.search_similar_text(
    query="spa services",
    hotel_id="hotel_123",
    top_k=5
)
```

## Configuration

The service automatically:
- Creates a Pinecone index named "conci" with integrated embedding if it doesn't exist
- Uses **llama-text-embed-v2** model for embedding generation (1024 dimensions)
- Configures the index with cosine similarity metric
- Sets up serverless specification based on your environment
- Maps the `chunk_text` field for automatic embedding

## Migration from Previous Version

If you were using the previous version with Google embeddings:

### What Changed:
- ❌ **Removed**: Google AI API dependency
- ❌ **Removed**: Manual embedding generation
- ✅ **Added**: Integrated embedding with llama-text-embed-v2
- ✅ **Added**: Automatic query embedding
- ✅ **Improved**: Lower latency and simpler architecture

### What You Need to Update:
1. Remove `GOOGLE_AI_API_KEY` from your environment (optional, no longer used)
2. Update your existing index or create a new one (the service handles this automatically)
3. No code changes needed - the API remains the same!

## Troubleshooting

1. **Connection errors**: Verify your Pinecone API key and environment settings
2. **Index creation failures**: Ensure you have proper permissions in Pinecone
3. **Test failures**: Make sure all dependencies are installed with `pip install -r requirement.txt`
4. **Embedding errors**: These are now handled by Pinecone internally - check your Pinecone account status

## Performance Benefits

With integrated embeddings, you get:
- 🚀 **Faster performance** - No external API calls for embeddings
- 💰 **Lower costs** - No separate embedding API charges
- 🔧 **Easier maintenance** - One less service to manage
- 📈 **Better scalability** - Pinecone handles embedding load balancing
- 🎯 **Consistent results** - Same model used for all operations

For more details, check the logs - the service provides comprehensive logging for debugging. 