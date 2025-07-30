#!/usr/bin/env python3
"""
RAG Search CLI Tool

A simple command-line interface for testing the Pinecone RAG search functionality.
This tool allows you to:
1. Search for text in your Pinecone index
2. Filter by hotel_id (optional)
3. View the top 3 most relevant results
4. See index statistics

Usage:
    python rag_search_cli.py

Requirements:
    - Valid Pinecone credentials in settings.py
    - Pinecone index with data already uploaded
"""

import asyncio
import sys
import os
from typing import Optional

# Add the parent directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.services.pinecone_raw_upsert import PineconeRawUpsertService


class RAGSearchCLI:
    """Command-line interface for RAG search testing"""
    
    def __init__(self):
        """Initialize the CLI with Pinecone service"""
        try:
            print("🚀 Initializing Pinecone RAG Search CLI...")
            self.service = PineconeRawUpsertService()
            print("✅ Connected to Pinecone successfully!")
        except Exception as e:
            print(f"❌ Failed to connect to Pinecone: {e}")
            print("Please check your Pinecone credentials in settings.py")
            sys.exit(1)
    
    def display_header(self):
        """Display the CLI header"""
        print("\n" + "="*70)
        print("🔍 PINECONE RAG SEARCH CLI")
        print("="*70)
        print("Search your hotel data using natural language queries")
        print("Type 'help' for commands, 'quit' to exit")
        print("="*70)
    
    def display_help(self):
        """Display help information"""
        print("\n📚 Available Commands:")
        print("  search <query>           - Search for text (e.g., 'search spa services')")
        print("  hotel <hotel_id> <query> - Search within specific hotel")
        print("  stats                    - Show index statistics")
        print("  help                     - Show this help message")
        print("  quit                     - Exit the CLI")
        print("\n💡 Examples:")
        print("  search luxury amenities")
        print("  hotel grand_plaza_hotel_001 dining options")
        print("  stats")
    
    async def display_stats(self):
        """Display Pinecone index statistics"""
        print("\n📊 Getting index statistics...")
        stats_result = self.service.get_index_stats()
        
        if stats_result["success"]:
            stats = stats_result["stats"]
            print(f"📈 Index Statistics:")
            print(f"  • Total vectors: {stats.get('total_vector_count', 'N/A')}")
            print(f"  • Dimension: {stats.get('dimension', 'N/A')}")
            print(f"  • Index fullness: {stats.get('index_fullness', 'N/A')}")
            print(f"  • Metric: {stats.get('metric', 'N/A')}")
            
            if 'namespaces' in stats:
                print("  • Namespaces:")
                for namespace, info in stats['namespaces'].items():
                    ns_name = namespace if namespace else '__default__'
                    vector_count = info.get('vector_count', 0)
                    print(f"    - {ns_name}: {vector_count} vectors")
        else:
            print(f"❌ Error getting stats: {stats_result['error']}")
    
    async def search_text(self, query: str, hotel_id: Optional[str] = None):
        """Search for text and display results"""
        print(f"\n🔍 Searching for: '{query}'")
        if hotel_id:
            print(f"🏨 Filtering by hotel: {hotel_id}")
        else:
            print("🌐 Searching across all hotels")
        
        print("⏳ Searching...")
        
        try:
            result = await self.service.search_similar_text(
                query=query,
                hotel_id=hotel_id,
                top_k=3
            )
            
            if result["success"]:
                count = result["count"]
                results = result["results"]
                
                print(f"\n📋 Found {count} results:")
                
                if count == 0:
                    print("   No matching results found.")
                    print("   💡 Try:")
                    print("     • Different search terms")
                    print("     • Broader queries")
                    print("     • Check if data has been indexed (may take time)")
                else:
                    for i, match in enumerate(results, 1):
                        print(f"\n   📄 Result {i}:")
                        
                        # Extract score and metadata
                        score = getattr(match, 'score', 'N/A')
                        
                        # Handle different response formats
                        if hasattr(match, 'metadata'):
                            metadata = match.metadata
                        elif hasattr(match, '__dict__'):
                            metadata = match.__dict__
                        else:
                            metadata = match if isinstance(match, dict) else {}
                        
                        # Display result information
                        print(f"     🎯 Score: {score}")
                        
                        hotel = metadata.get('hotel_id', 'Unknown')
                        print(f"     🏨 Hotel: {hotel}")
                        
                        word_count = metadata.get('word_count', 'N/A')
                        print(f"     📝 Word count: {word_count}")
                        
                        # Display text preview (truncated)
                        text = metadata.get('text', '')
                        if text:
                            preview_length = 200
                            if len(text) > preview_length:
                                preview = text[:preview_length] + "..."
                            else:
                                preview = text
                            print(f"     📖 Text: {preview}")
                        else:
                            print("     📖 Text: [No text available]")
                        
                        print("     " + "-"*50)
            else:
                print(f"❌ Search failed: {result['error']}")
                
        except Exception as e:
            print(f"❌ Search error: {e}")
    
    def parse_command(self, user_input: str) -> tuple:
        """Parse user input into command and arguments"""
        parts = user_input.strip().split()
        if not parts:
            return None, []
        
        command = parts[0].lower()
        args = parts[1:]
        return command, args
    
    async def run(self):
        """Main CLI loop"""
        self.display_header()
        await self.display_stats()
        
        while True:
            try:
                # Get user input
                user_input = input("\n🔍 Enter command: ").strip()
                
                if not user_input:
                    continue
                
                command, args = self.parse_command(user_input)
                
                if command is None:
                    continue
                elif command in ['quit', 'exit', 'q']:
                    print("\n👋 Goodbye!")
                    break
                elif command == 'help':
                    self.display_help()
                elif command == 'stats':
                    await self.display_stats()
                elif command == 'search':
                    if not args:
                        print("❌ Please provide a search query. Example: search spa services")
                        continue
                    query = ' '.join(args)
                    await self.search_text(query)
                elif command == 'hotel':
                    if len(args) < 2:
                        print("❌ Please provide hotel_id and query. Example: hotel grand_plaza_hotel_001 dining options")
                        continue
                    hotel_id = args[0]
                    query = ' '.join(args[1:])
                    await self.search_text(query, hotel_id)
                else:
                    print(f"❌ Unknown command: {command}")
                    print("Type 'help' for available commands")
                    
            except KeyboardInterrupt:
                print("\n\n👋 Interrupted by user. Goodbye!")
                break
            except Exception as e:
                print(f"❌ Unexpected error: {e}")
                print("Type 'help' for available commands")


async def main():
    """Main function"""
    print("=== Pinecone RAG Search CLI ===")
    print("Interactive search tool for your hotel data")
    print("Powered by Pinecone integrated embeddings (llama-text-embed-v2)")
    
    cli = RAGSearchCLI()
    await cli.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
    except Exception as e:
        print(f"❌ Failed to start CLI: {e}")
        sys.exit(1) 