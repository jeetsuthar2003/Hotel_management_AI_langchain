# RAG Search CLI Tool

A command-line interface for testing your Pinecone RAG (Retrieval-Augmented Generation) search functionality.

## Features

- 🔍 **Interactive Search**: Search your hotel data using natural language queries
- 🏨 **Hotel Filtering**: Filter search results by specific hotel IDs
- 📊 **Index Statistics**: View your Pinecone index stats and vector counts
- 🎯 **Top 3 Results**: Get the most relevant search results with scores
- 🚀 **Real-time**: Uses Pinecone's integrated embeddings for fast searches

## Usage

### Starting the CLI

```bash
# Activate your virtual environment
source test_venv/bin/activate

# Run the CLI tool
python tests/rag_search_cli.py
```

### Available Commands

| Command | Description | Example |
|---------|-------------|---------|
| `search <query>` | Search across all hotels | `search spa services` |
| `hotel <hotel_id> <query>` | Search within specific hotel | `hotel grand_plaza_hotel_001 dining` |
| `stats` | Show index statistics | `stats` |
| `help` | Show available commands | `help` |
| `quit` | Exit the CLI | `quit` |

### Example Session

```
🔍 Enter command: search luxury amenities

🔍 Searching for: 'luxury amenities'
🌐 Searching across all hotels
⏳ Searching...

📋 Found 2 results:

   📄 Result 1:
     🎯 Score: 0.85
     🏨 Hotel: grand_plaza_hotel_001
     📝 Word count: 45
     📖 Text: Welcome to Grand Plaza Hotel, a luxury 5-star establishment...
     --------------------------------------------------

   📄 Result 2:
     🎯 Score: 0.78
     🏨 Hotel: grand_plaza_hotel_001
     📝 Word count: 38
     📖 Text: Our hotel features spacious rooms with stunning views...
     --------------------------------------------------
```

### Hotel-Specific Search

```
🔍 Enter command: hotel grand_plaza_hotel_001 spa treatments

🔍 Searching for: 'spa treatments'
🏨 Filtering by hotel: grand_plaza_hotel_001
⏳ Searching...

📋 Found 1 results:

   📄 Result 1:
     🎯 Score: 0.92
     🏨 Hotel: grand_plaza_hotel_001
     📝 Word count: 42
     📖 Text: Full-service spa with massage and wellness treatments...
```

## Requirements

- Valid Pinecone credentials in your `settings.py`
- Pinecone index with hotel data already uploaded
- Python virtual environment with required dependencies

## Troubleshooting

### No Results Found
If you're getting 0 results:
1. **Check indexing delay**: New data may take time to be searchable
2. **Try broader queries**: Use more general terms
3. **Verify data upload**: Use `stats` command to check if vectors exist
4. **Check hotel_id**: Ensure the hotel ID exists in your data

### Connection Issues
If the CLI fails to start:
1. Check your Pinecone API key in `settings.py`
2. Verify your Pinecone environment/region settings
3. Ensure your virtual environment is activated
4. Check network connectivity

### Search Quality Tips
- Use natural language queries (e.g., "luxury amenities" instead of "luxury")
- Be specific but not too narrow
- Try synonyms if initial searches don't work well
- Hotel names and amenity types usually work well

## Technical Details

- **Embedding Model**: Uses Pinecone's integrated `llama-text-embed-v2` model
- **Search Method**: Leverages `search_records` API for automatic query embedding
- **Result Limit**: Returns top 3 most relevant results
- **Namespace**: Searches in the `__default__` namespace

## Examples of Good Queries

- `spa services` - Find spa-related content
- `dining restaurants` - Find restaurant information
- `luxury amenities` - Find premium features
- `business meeting` - Find meeting facilities
- `room types` - Find accommodation information
- `airport shuttle` - Find transportation options

Enjoy testing your RAG search functionality! 🚀 