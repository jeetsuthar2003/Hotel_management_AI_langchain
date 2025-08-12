#!/usr/bin/env python3
"""
Simple RAG Agent CLI

A clean command-line interface for testing the RAG-integrated concierge agent.
Shows search layer results and generation layer response.
"""

import asyncio
import sys
import os
from typing import Optional

# Add the parent directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.agents.conci_agent import process_user_query_with_rag
from app.services.pinecone_raw_upsert import PineconeRawUpsertService


class SimpleRAGCLI:
    """Simple CLI for testing RAG-integrated agent"""
    
    def __init__(self):
        """Initialize the CLI"""
        self.default_conci_id = "001"
        self.pinecone_service = PineconeRawUpsertService()
        print("RAG Agent Test CLI initialized")
        print("Default conci_id: 001")
        print("Type 'quit' to exit")
    
    async def process_query(self, query: str):
        """Process user query and show search + generation layers"""
        print(f"\nUser Input: {query}")
        print("=" * 60)
        
        try:
            # Get raw search results from Pinecone
            search_result = await self.pinecone_service.search_similar_text(
                query=query,
                hotel_id="HOTEL_001",  # Filter for hotel 001
                top_k=3
            )
            
            # Show search layer results
            print("SEARCH LAYER RESULTS:")
            print("-" * 30)
            
            if search_result["success"] and search_result.get("results"):
                results = search_result["results"]
                for i, result in enumerate(results, 1):
                    # Extract metadata
                    if hasattr(result, 'metadata'):
                        metadata = result.metadata
                    elif hasattr(result, '__dict__'):
                        metadata = result.__dict__
                    else:
                        metadata = result if isinstance(result, dict) else {}
                    
                    text = metadata.get('text', 'No text available')
                    score = getattr(result, 'score', 0)
                    
                    print(f"Result {i} (Score: {score:.3f}):")
                    print(text)
                    print()
            else:
                print("No relevant search results found")
            
            print("=" * 60)
            
            # Now get the agent generation
            result = await process_user_query_with_rag(
                user_input=query,
                conci_id=self.default_conci_id,
                chat_history=[]
            )
            
            # Show generation layer
            print("GENERATION LAYER:")
            print("-" * 30)
            
            if result.get("success"):
                response = result.get("response", "No response generated")
                print(response)
            else:
                print(f"Error: {result.get('error', 'Unknown error')}")
                
        except Exception as e:
            print(f"Exception: {e}")
    
    async def run(self):
        """Main CLI loop"""
        print("\n" + "=" * 60)
        print("RAG AGENT TEST CLI")
        print("=" * 60)
        
        while True:
            try:
                # Get user input
                user_input = input("\nEnter your query: ").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("Goodbye!")
                    break
                
                # Process the query
                await self.process_query(user_input)
                    
            except KeyboardInterrupt:
                print("\nGoodbye!")
                break
            except Exception as e:
                print(f"Error: {e}")


async def main():
    """Main function"""
    print("=== Simple RAG Agent CLI ===")
    print("Clean interface for testing RAG-integrated agent")
    
    cli = SimpleRAGCLI()
    await cli.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGoodbye!")
    except Exception as e:
        print(f"Failed to start CLI: {e}")
        sys.exit(1)
