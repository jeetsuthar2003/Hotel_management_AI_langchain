from typing import List, Dict, Any, Optional
import logging
from app.services.pinecone_raw_upsert import PineconeRawUpsertService
from app.utils.get_hotel_id import get_hotel_id_by_conci_id_async

logger = logging.getLogger(__name__)

class RAGContextService:
    """Service to provide RAG context for the concierge agent"""
    
    def __init__(self):
        """Initialize the RAG context service"""
        try:
            self.pinecone_service = PineconeRawUpsertService()
            logger.info("RAG Context Service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize RAG Context Service: {e}")
            self.pinecone_service = None
    
    async def get_relevant_context(self, query: str, conci_id: str, top_k: int = 3) -> str:
        """
        Get relevant context from RAG system based on user query and conci_id
        
        Args:
            query: User's query/message
            conci_id: The concierge ID to determine hotel context
            top_k: Number of relevant chunks to retrieve
            
        Returns:
            Formatted context string to be added to the agent prompt
        """
        try:
            if not self.pinecone_service:
                logger.warning("Pinecone service not available, returning empty context")
                return ""
            
            # Get hotel_id from conci_id
            hotel_id = await get_hotel_id_by_conci_id_async(conci_id)
            
            if not hotel_id:
                logger.warning(f"Could not find hotel_id for conci_id '{conci_id}', searching all hotels")
                hotel_id = None
            
            # Search for relevant context using RAG
            search_result = await self.pinecone_service.search_similar_text(
                query=query,
                hotel_id=hotel_id,
                top_k=top_k
            )
            
            if not search_result["success"]:
                logger.error(f"RAG search failed: {search_result['error']}")
                return ""
            
            # Format the results into context
            context_parts = []
            results = search_result.get("results", [])
            
            if not results:
                logger.info(f"No relevant context found for query: '{query}'")
                return ""
            
            context_parts.append("🔍 **Relevant Hotel Information:**")
            
            for i, result in enumerate(results, 1):
                # Extract information from result
                score = getattr(result, 'score', 0)
                
                # Handle different metadata formats
                if hasattr(result, 'metadata'):
                    metadata = result.metadata
                elif hasattr(result, '__dict__'):
                    metadata = result.__dict__
                else:
                    metadata = result if isinstance(result, dict) else {}
                
                # Extract text and other details
                text = metadata.get('text', 'No text available')
                result_hotel_id = metadata.get('hotel_id', 'Unknown')
                word_count = metadata.get('word_count', 'N/A')
                
                # Format each result
                context_parts.append(f"\n**Context {i}** (Relevance: {score:.3f}):")
                context_parts.append(f"Hotel: {result_hotel_id}")
                context_parts.append(f"Content: {text}")
                
                # Add separator between results
                if i < len(results):
                    context_parts.append("---")
            
            context = "\n".join(context_parts)
            logger.info(f"Generated RAG context with {len(results)} relevant chunks for query: '{query}'")
            
            return context
            
        except Exception as e:
            logger.error(f"Error getting RAG context: {e}")
            return ""
    
    def format_context_for_agent(self, user_query: str, rag_context: str) -> str:
        """
        Format the RAG context to be included in the agent's system prompt
        
        Args:
            user_query: The user's original query
            rag_context: The relevant context from RAG system
            
        Returns:
            Formatted context string for the agent
        """
        if not rag_context.strip():
            return ""
        
        formatted_context = f"""

**📚 RELEVANT HOTEL KNOWLEDGE (RAG Context):**
Based on the user's query "{user_query}", here is relevant information from your hotel's knowledge base:

{rag_context}

**📋 Instructions:**
- Use this contextual information to provide accurate and detailed responses
- If the context contains specific details (prices, timings, locations), use them in your response
- Only reference information that's directly relevant to the user's question
- If context doesn't match the user's query, rely on your general hotel knowledge

---
"""
        return formatted_context

# Global RAG context service instance
_rag_context_service: Optional[RAGContextService] = None

def get_rag_context_service() -> RAGContextService:
    """Get the RAG context service (singleton pattern)"""
    global _rag_context_service
    if _rag_context_service is None:
        _rag_context_service = RAGContextService()
    return _rag_context_service 