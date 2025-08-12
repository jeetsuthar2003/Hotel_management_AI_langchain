from typing import List, Dict, Any
import logging
from pinecone import Pinecone, ServerlessSpec
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.config.settings import settings
import uuid
import hashlib

logger = logging.getLogger(__name__)

class PineconeRawUpsertService:
    """Service to handle raw text upserting to Pinecone with chunking using integrated embeddings"""
    
    def __init__(self):
        """Initialize Pinecone client using integrated embedding model"""
        self.pc = Pinecone(api_key=settings.PINECONE_API_KEY)
        self.index_name = "conci"
        
        # Text splitter to keep chunks under 300 words
        # Approximately 300 words = ~1500 characters (5 chars per word average)
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1500,  # ~300 words
            chunk_overlap=150,  # 10% overlap to maintain context
            length_function=len,
            separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""]
        )
        
        self._ensure_index_exists()
    
    def _ensure_index_exists(self):
        """Create index if it doesn't exist (with integrated embedding)"""
        try:
            existing_indexes = [index.name for index in self.pc.list_indexes()]
            
            if self.index_name not in existing_indexes:
                logger.info(f"Creating new Pinecone index with integrated embedding: {self.index_name}")
                # Create index with integrated embedding using llama-text-embed-v2
                self.pc.create_index_for_model(
                    name=self.index_name,
                    cloud="aws",
                    region=settings.PINECONE_ENVIRONMENT,
                    embed={
                        "model": "llama-text-embed-v2",
                        "field_map": {"text": "text"}
                    }
                )
            
            self.index = self.pc.Index(self.index_name)
            logger.info(f"Connected to Pinecone index: {self.index_name}")
            
        except Exception as e:
            logger.error(f"Error setting up Pinecone index: {e}")
            raise
    
    def _generate_chunk_id(self, hotel_id: str, chunk_text: str) -> str:
        """Generate unique ID for each chunk"""
        # Create a hash of the content for uniqueness
        content_hash = hashlib.md5(chunk_text.encode()).hexdigest()[:8]
        return f"{hotel_id}_{content_hash}"
    
    def _count_words(self, text: str) -> int:
        """Count words in text"""
        return len(text.split())
    
    async def upsert_raw_text(self, raw_text: str, hotel_id: str) -> Dict[str, Any]:
        """
        Chunk raw text and upsert to Pinecone with hotel_id metadata using integrated embeddings
        
        Args:
            raw_text: The raw text to be processed and stored
            hotel_id: Hotel identifier to be stored as metadata
            
        Returns:
            Dict containing success status and details
        """
        try:
            # Validate inputs
            if not raw_text or not raw_text.strip():
                raise ValueError("raw_text cannot be empty")
            
            if not hotel_id or not hotel_id.strip():
                raise ValueError("hotel_id cannot be empty")
            
            # Split text into chunks
            text_chunks = self.text_splitter.split_text(raw_text.strip())
            
            # Filter chunks that are too long (over 300 words)
            valid_chunks = []
            for chunk in text_chunks:
                word_count = self._count_words(chunk)
                if word_count <= 300:
                    valid_chunks.append(chunk)
                else:
                    logger.warning(f"Chunk has {word_count} words, skipping: {chunk[:100]}...")
            
            if not valid_chunks:
                raise ValueError("No valid chunks found after filtering")
            
            logger.info(f"Processing {len(valid_chunks)} chunks for hotel_id: {hotel_id}")
            
            # Prepare records for upsert using integrated embedding
            # Pinecone will handle embedding generation automatically
            records = []
            for i, chunk in enumerate(valid_chunks):
                chunk_id = self._generate_chunk_id(hotel_id, chunk)
                
                record = {
                    "_id": chunk_id,
                    "text": chunk,  # Use 'text' field name as expected by the index
                    "hotel_id": hotel_id,
                    "word_count": self._count_words(chunk),
                    "created_at": str(uuid.uuid4())
                }
                records.append(record)
            
            # Upsert records to Pinecone using integrated embedding
            # Process in batches of 96 (limit for text records with integrated embedding)
            batch_size = 96
            total_upserted = 0
            vector_ids = []
            
            for i in range(0, len(records), batch_size):
                batch = records[i:i + batch_size]
                try:
                    # Use upsert_records for integrated embedding
                    response = self.index.upsert_records(
                        namespace="__default__",  # Use explicit default namespace
                        records=batch
                    )
                    total_upserted += len(batch)
                    vector_ids.extend([record["_id"] for record in batch])
                    logger.info(f"Successfully upserted batch {i//batch_size + 1} with {len(batch)} records")
                except Exception as batch_error:
                    logger.error(f"Error upserting batch {i//batch_size + 1}: {batch_error}")
                    raise
            
            result = {
                "success": True,
                "hotel_id": hotel_id,
                "chunks_processed": len(valid_chunks),
                "total_original_chunks": len(text_chunks),
                "upserted_count": total_upserted,
                "vector_ids": vector_ids
            }
            
            logger.info(f"Successfully upserted {total_upserted} records for hotel_id: {hotel_id}")
            return result
            
        except Exception as e:
            logger.error(f"Error upserting text for hotel_id {hotel_id}: {e}")
            return {
                "success": False,
                "error": str(e),
                "hotel_id": hotel_id
            }
    
    def get_index_stats(self) -> Dict[str, Any]:
        """Get statistics about the Pinecone index"""
        try:
            stats = self.index.describe_index_stats()
            return {
                "success": True,
                "stats": stats
            }
        except Exception as e:
            logger.error(f"Error getting index stats: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def search_similar_text(self, query: str, hotel_id: str = None, top_k: int = 5) -> Dict[str, Any]:
        """
        Search for similar text chunks in Pinecone using integrated embedding
        
        Args:
            query: The search query (will be automatically embedded)
            hotel_id: Optional hotel_id to filter results
            top_k: Number of results to return
            
        Returns:
            Dict containing search results
        """
        try:
            # Prepare search parameters without filter (will filter client-side)
            search_params = {
                "namespace": "__default__",  # Use explicit default namespace
                "query": {
                    "inputs": {"text": query},
                    "top_k": top_k * 3 if hotel_id else top_k  # Get more results if filtering needed
                },
                "fields": ["text", "hotel_id", "word_count"]
            }
            
            # Log search information
            if hotel_id:
                logger.info(f"Searching with hotel_id filter (client-side): {hotel_id}")
            else:
                logger.info("Searching across all hotels")
            
            # Use the updated search method for integrated embedding
            # This is the correct method for Pinecone 2025-04 API
            search_results = self.index.search(**search_params)
            
            # Handle the new response format
            results = []
            if search_results and hasattr(search_results, 'result') and hasattr(search_results.result, 'hits'):
                # New API format: response.result.hits
                for hit in search_results.result.hits:
                    # Create a standardized result format
                    result_item = type('SearchResult', (), {
                        'score': hit.get('_score', 0),
                        'metadata': hit.get('fields', {})
                    })()
                    # Add the id to metadata for consistency
                    result_item.metadata['id'] = hit.get('_id', '')
                    results.append(result_item)
            elif search_results and hasattr(search_results, 'matches'):
                # Fallback for older format if still present
                results = search_results.matches
            elif isinstance(search_results, dict) and 'result' in search_results:
                # Handle dict format
                hits = search_results.get('result', {}).get('hits', [])
                for hit in hits:
                    result_item = type('SearchResult', (), {
                        'score': hit.get('_score', 0),
                        'metadata': hit.get('fields', {})
                    })()
                    result_item.metadata['id'] = hit.get('_id', '')
                    results.append(result_item)
            
            # Filter by hotel_id on client side if specified
            if hotel_id and results:
                filtered_results = []
                for result in results:
                    # Extract hotel_id from metadata
                    result_hotel_id = None
                    if hasattr(result, 'metadata'):
                        result_hotel_id = result.metadata.get('hotel_id')
                    elif hasattr(result, '__dict__'):
                        result_hotel_id = result.__dict__.get('hotel_id')
                    
                    # Include if hotel_id matches
                    if result_hotel_id == hotel_id:
                        filtered_results.append(result)
                
                # Limit to requested top_k after filtering
                results = filtered_results[:top_k]
                logger.info(f"Filtered results to {len(results)} items matching hotel_id '{hotel_id}'")
            
            logger.info(f"Search completed. Found {len(results)} results for query: '{query}'")
            
            return {
                "success": True,
                "query": query,
                "results": results,
                "count": len(results) if results else 0
            }
            
        except Exception as e:
            logger.error(f"Error searching similar text: {e}")
            logger.error(f"Full error details: {type(e).__name__}: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "query": query
            } 