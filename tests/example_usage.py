"""
Example usage of PineconeRawUpsertService with Integrated Embeddings

This script demonstrates how to use the Pinecone service with integrated embeddings to:
1. Upsert raw text with hotel_id metadata (Pinecone handles embedding automatically)
2. Search for similar content (Pinecone handles query embedding automatically)
3. Get index statistics

Run this script after installing dependencies:
pip install -r requirement.txt
"""

import asyncio
import sys
import os

# Add the parent directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from app.services.pinecone_raw_upsert import PineconeRawUpsertService

async def main():
    """Example usage of the Pinecone service with integrated embeddings"""
    
    # Sample hotel information
    hotel_id = "HOTEL_001"
    
    sample_hotel_info = """
    General Information
Welcome to The Obsidian Tower, a place where timeless elegance meets modern luxury.
Nestled in the heart of the city, our hotel is a sanctuary for travelers seeking comfort,
convenience, and curated experiences. Whether you're here for business, leisure, or a bit of
both, we promise to make your stay seamless and memorable.
Our 5-star property offers a wide range of services and experiences for every guest — from
dining to wellness, from entertainment to efficient in-room controls. The warm hospitality of our
staff ensures that every request is met with a smile and every stay becomes a cherished
memory.
We are conveniently located just 15 minutes from the airport and a stone’s throw from popular
tourist and business hubs. Whether you’re exploring local culture or hosting high-profile
meetings, Obsidian Horizon provides the perfect base.
History of the Hotel
Obsidian Horizon was founded in 2012 with a vision to redefine hospitality in the modern era.
Inspired by the elegance of obsidian — a rare, natural volcanic glass — the hotel reflects luxury,
refinement, and strength.
The design of the hotel blends art deco influences with contemporary styling. Every corner of
the hotel is crafted to tell a story — a story of legacy, comfort, and attention to detail. Over the
years, we have served thousands of satisfied guests from around the globe, continuously
evolving to match the needs of the modern traveler while keeping our roots grounded in
traditional service values.
Departments at Your Service
Our hotel has several departments working around the clock to ensure your comfort and safety:
● Room Service – Available 24/7 to deliver meals and beverages straight to your room.
● Housekeeping – Ensuring clean, fresh, and well-maintained rooms daily.
● Maintenance – For any technical issues in your room, from lights to appliances.
● Security – Available 24/7 to guarantee a safe and secure stay.
● Medical Assistance – First-aid and emergency support available on call.
● Luggage Assistance – Help with carrying, storing, or moving your luggage.
● Front Desk – Your go-to for general queries, reservations, and concierge services.
Dining Options:
We offer a range of culinary experiences to satisfy every palate:
● Saffron (Indian cuisine): Located on Lobby Level 1, open 24 hours. Enjoy North and
South Indian delicacies such as Butter Chicken, Paneer Tikka Masala, Hyderabadi
Biryani, and Masala Dosa.
● Xin-Chai (Chinese cuisine): Located on Lobby Level 1, open 24 hours. Sample dishes
like Kung Pao Chicken, Schezwan Noodles, Spring Rolls, and Vegetable Dumplings.
● Grill Street (American cuisine): Located on Lobby Level 1, open from 6 PM to 11 PM.
Indulge in Cheeseburgers, Grilled Ribs, Caesar Salad, Buffalo Wings, and Classic Fries.
Spa: Mindfull Spa
Located on Lobby Level 2 and open from 10 AM to 8 PM. Rejuvenate with our wide range of
spa treatments, including:
Massage – $200
Facial – $100
Body Treatment – $200
Haircut – $50
Pedicure – $100
Manicure – $100
Gym: Obsidian Gym
Our state-of-the-art fitness center is available from 6 AM to 10 PM, located on Lobby Level 2.
Equipped with cardio machines, free weights, and resistance equipment, the gym is ideal for
maintaining your workout routine while traveling.
Swimming Pool: Dip Dive
Take a refreshing swim or simply relax by the pool at our ground-level facility, open from 6 AM to
10 PM daily. Pool towels and loungers are available on-site.
Other Services:
● Laundry & Dry Cleaning: Available upon request via housekeeping.
● 24/7 Front Desk Support: For anything you need during your stay
● Luggage Storage: Safe storage available for early arrivals or late check-outs.
● Medical Support: Contact the front desk immediately for medical assistance.
● Housekeeping: Daily cleaning and turndown service. Special requests are welcomed.
At Obsidian Palace, every detail is curated to offer you a luxurious and worry-free experience.
For any additional needs or questions, our front desk and hotel staff are always ready to help.
Policies and terms
We’re thrilled to have you with us. To ensure a smooth and comfortable experience for
everyone, please review the following policies during your stay.
Check-In & Check-Out
Guests can check in from 2:00 PM onwards. Check-out is by 12:00 PM (noon). If you require an
early check-in or late check-out, let our front desk know in advance — we’ll do our best to
accommodate based on availability.
ID & Guest Age
All guests must present a valid government-issued ID at check-in. The minimum age to book a
room is 18. Anyone under 18 must be accompanied by a guardian.
Visitors
Visitors are welcome between 8:00 AM and 10:00 PM. For overnight stays, visitors must be
registered with the front desk. We reserve the right to restrict entry to unregistered guests.
Payments
Room payments are collected at check-in unless otherwise arranged. We accept all major
cards, UPI, and online banking. Any extra charges (meals, spa, etc.) will be added to your final
bill at check-out.
Cancellations
You can cancel your booking up to 24 hours before check-in to receive a full refund. No-shows
or late cancellations will be charged for one night. Refunds are processed within 7 working
days.
Smoking & Alcohol
Our hotel maintains a smoke-free environment indoors. If you smoke in your room, a ₹5,000
cleaning fee will be charged. Alcohol may be consumed responsibly inside guest rooms by
those of legal drinking age. Public intoxication may result in removal without refund.
Quiet Hours
To ensure everyone’s comfort, quiet hours are observed from 10:00 PM to 7:00 AM. Loud
music or parties inside rooms are not permitted.
Safety
Please keep your door locked and store valuables in the room safe. We’re not responsible for
lost or unattended items. CCTV is active in public areas for guest safety.
Damages
Guests are responsible for any damage to furniture, fixtures, or hotel property. Repair or
replacement costs will be added to your bill.
Pets
Pets are not allowed unless staying in a designated pet-friendly room booked in advance.
Service animals are permitted with documentation.
Housekeeping & Laundry
Rooms are cleaned daily between 9:00 AM and 5:00 PM. Laundry and dry-cleaning are
available; same-day return is possible for items submitted before 11:00 AM.
Emergencies
For medical assistance, fire, or urgent help, just dial ‘0’ from your room. A doctor is on-call 24/7.
Wi-Fi
High-speed internet is free for all guests. We ask that you refrain from using it for illegal or
unsafe online activity.
Lost & Found
Forgot something? Items left behind are kept at the front desk for up to 30 days before being
donated or discarded.
Parking
Valet parking is complimentary for registered guests. While we take utmost care, the hotel is not
responsible for any damage or loss in the parking area.
Explore the Neighborhood – The Obsidian Tower
Step out and discover the charm surrounding The Obsidian Tower. Just minutes away, you’ll find
peaceful nature escapes, vibrant cultural spots, and unique experiences to remember.
Obsidian Lakefront
Only a 10-minute walk from the hotel, this serene lake is ideal for morning walks, evening
reflections, or quiet reading by the water. Benches line the path and the sunset view is magical.
Crystal Gardens
Located 4 kilometers away, Crystal Gardens is a lush, well-maintained park known for its flower
trails and open-air yoga sessions. It’s perfect for a relaxing half-day stroll or casual picnic.
Skytrail Ridge
If you're up for a bit of adventure, this beginner-friendly trek starts 7 kilometers from the hotel. It
takes around 45 minutes to reach the summit, offering panoramic views of the city skyline and
nearby hills. Early mornings or just before sunset are ideal.
Morning Jog Route
For fitness lovers, a paved jogging trail begins just outside our gate and loops around the
neighborhood. The 3.5 km track passes cafes, small art installations, and tree-lined paths. It’s
safe, quiet, and well-lit.
The City Art Gallery & Museum
Only 3.5 kilometers away, this space features rotating exhibits of local and international art,
photography, and sculpture. Entry is free on Wednesdays. The museum café is worth visiting
too.
Night Bazaar
Every evening from 6 PM to midnight, just 10 minutes from the hotel, the Night Bazaar comes
alive with street food, hand-crafted souvenirs, live music, and local snacks. It’s a colorful and fun
evening escape that guests absolutely love.
Hotel Services & Assistance – The Obsidian Tower
Concierge & Guest Services
Our concierge desk is available 24/7 to assist with anything you need — local
recommendations, booking a cab, arranging flowers, sending parcels, or making dinner
reservations. Just ask.
Transportation & Travel Help
We offer airport pick-up and drop services upon request. Need help booking a cab or a rental
car? We’re happy to arrange local transport or help plan short trips nearby.
Luggage Assistance
Our bell desk will help you with your bags during check-in, check-out, or anytime during your
stay. Luggage storage is available if you arrive early or leave late.
Emergency Contacts
In case of emergencies:
● Hotel Emergency Line: Dial ‘0’
● Nearby Hospital: CityCare Hospital (2.3 km)
● Local Police Station: Sector 12, opposite CityMall
Nearby Essentials
If you need a quick stop for essentials:
● Pharmacy: Medico24, 500m from hotel
● ATM: HDFC Bank ATM, right next to the main gate
● Supermarket: FreshMart, 300m down the street
    """
    
    try:
        # Initialize the service (uses Pinecone's integrated embedding with llama-text-embed-v2)
        print("🚀 Initializing Pinecone service with integrated embeddings...")
        service = PineconeRawUpsertService()
        
        # Get initial index stats
        print("\n📊 Getting initial index statistics...")
        stats = service.get_index_stats()
        if stats["success"]:
            print(f"Index stats: {stats['stats']}")
        else:
            print(f"Error getting stats: {stats['error']}")
        
        # Upsert hotel information (Pinecone will automatically create embeddings)
        print(f"\n📝 Upserting hotel information for {hotel_id}...")
        print("   Note: Pinecone will automatically generate embeddings using llama-text-embed-v2")
        result = await service.upsert_raw_text(sample_hotel_info, hotel_id)
        
        if result["success"]:
            print("✅ Successfully upserted hotel information!")
            print(f"   📊 Chunks processed: {result['chunks_processed']}")
            print(f"   📦 Records upserted: {result['upserted_count']}")
            print(f"   🆔 Record IDs: {result['vector_ids'][:3]}..." if len(result['vector_ids']) > 3 else f"   🆔 Record IDs: {result['vector_ids']}")
            
            # Wait a moment for indexing to complete
            print("   ⏳ Waiting 10 seconds for indexing to complete...")
            await asyncio.sleep(10)
        else:
            print(f"❌ Error upserting text: {result['error']}")
            return
        
        # Example searches (Pinecone will automatically embed the query text)
        print(f"\n🔍 Searching for similar content...")
        print("   Note: Pinecone will automatically embed query text using llama-text-embed-v2")
        
        # First, try a simple test query that should match
        print(f"\n   🧪 Testing with simple query that should match...")
        test_query = "Grand Plaza Hotel"
        test_result = await service.search_similar_text(test_query, hotel_id=None, top_k=3)
        
        if test_result["success"]:
            print(f"   Test Query: '{test_query}' -> Found {test_result['count']} results")
            if test_result["results"] and len(test_result["results"]) > 0:
                print("   ✅ Basic search is working!")
            else:
                print("   ⚠️  No results for test query - may need more time for indexing")
        else:
            print(f"   ❌ Test query failed: {test_result['error']}")
        
        # Example searches
        search_queries = [
            "spa and wellness services",
            "restaurant dining options", 
            "room types and suites",
            "business meeting facilities",
            "airport transportation"
        ]
        
        for query in search_queries:
            print(f"\n   Query: '{query}'")
            search_result = await service.search_similar_text(query, hotel_id, top_k=3)
            
            if search_result["success"]:
                print(f"   Found {search_result['count']} results:")
                if search_result["results"] and len(search_result["results"]) > 0:
                    for i, match in enumerate(search_result["results"], 1):
                        score = getattr(match, 'score', 'N/A')
                        # Handle different response formats
                        if hasattr(match, 'metadata'):
                            metadata = match.metadata
                        elif hasattr(match, '__dict__'):
                            metadata = match.__dict__
                        else:
                            metadata = match if isinstance(match, dict) else {}
                        
                        text_preview = metadata.get('text', '')[:100] + "..." if len(metadata.get('text', '')) > 100 else metadata.get('text', '')
                        print(f"     {i}. Score: {score} | Preview: {text_preview}")
                else:
                    print("     No results found - this might be because:")
                    print("     1. The query doesn't match the stored content well")
                    print("     2. There might be a delay in indexing")
                    print("     3. The text content might not contain relevant keywords")
            else:
                print(f"   ❌ Search error: {search_result['error']}")
        
        # Test cross-hotel search (search without hotel filter)
        print(f"\n🌐 Testing cross-hotel search (no hotel filter)...")
        cross_search_result = await service.search_similar_text("luxury accommodations", hotel_id=None, top_k=5)
        
        if cross_search_result["success"]:
            print(f"   Found {cross_search_result['count']} results across all hotels:")
            if cross_search_result["results"] and len(cross_search_result["results"]) > 0:
                for i, match in enumerate(cross_search_result["results"], 1):
                    score = getattr(match, 'score', 'N/A')
                    # Handle different response formats
                    if hasattr(match, 'metadata'):
                        metadata = match.metadata
                    elif hasattr(match, '__dict__'):
                        metadata = match.__dict__
                    else:
                        metadata = match if isinstance(match, dict) else {}
                    
                    hotel = metadata.get('hotel_id', 'unknown')
                    text_preview = metadata.get('text', '')[:80] + "..." if len(metadata.get('text', '')) > 80 else metadata.get('text', '')
                    print(f"     {i}. Hotel: {hotel} | Score: {score} | Preview: {text_preview}")
            else:
                print("     No results found across all hotels")
        else:
            print(f"   ❌ Cross-search error: {cross_search_result['error']}")
        
        # Get updated index stats
        print("\n📊 Getting updated index statistics...")
        updated_stats = service.get_index_stats()
        if updated_stats["success"]:
            print(f"Updated index stats: {updated_stats['stats']}")
        
        print("\n🎉 Example completed successfully!")
        print("\n💡 Key Benefits of Integrated Embeddings:")
        print("   ✅ No need to manage embedding models yourself")
        print("   ✅ Automatic embedding generation for both upsert and search")
        print("   ✅ Optimized performance with llama-text-embed-v2 model")
        print("   ✅ Consistent embeddings across all operations")
        print("   ✅ Reduced latency and complexity")
        
    except Exception as e:
        print(f"❌ Error running example: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("=== Pinecone RAG Service with Integrated Embeddings Example ===")
    print("This example demonstrates the PineconeRawUpsertService using integrated embeddings")
    print("Pinecone automatically handles embedding generation using llama-text-embed-v2")
    print("Make sure you have valid Pinecone credentials in your settings.py")
    print("=" * 70)
    
    # Run the async main function
    asyncio.run(main()) 