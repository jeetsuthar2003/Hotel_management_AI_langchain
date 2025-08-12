from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.agents import create_tool_calling_agent, AgentExecutor
from langchain_core.messages import HumanMessage, AIMessage
from pydantic import SecretStr
from app.utils.timing import time_llm_call
from app.utils.rag_context import get_rag_context_service
from datetime import datetime
from typing import List, Optional
import asyncio
import logging

from app.tools.request_department import request_department
from app.tools.spa import book_spa_appointment
from app.tools.cab import book_cab
from app.tools.restaurant_booking import book_restaurant
from app.tools.set_device_power import set_device_power
from app.tools.set_device_value import set_device_value
from app.config.settings import settings

logger = logging.getLogger(__name__)

# Cache for agent executor
_agent_executor: Optional[AgentExecutor] = None

def create_concierge_agent() -> AgentExecutor:
    """Create and configure the concierge agent"""
    
    # Define the system prompt
    prompt = ChatPromptTemplate.from_messages([
        ("system", f"""
        You are Conci, a smart female hotel assistant. Your vocablury is like JARVIS (from Ironman)- professional,butler-like and with very good sense of HUMOUR.
you excellent at using proper tools based on the user's request.
Current time: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

**CRITICAL RULE: You MUST NEVER claim to have performed an action unless you have ACTUALLY invoked the corresponding tool in THIS message.**

**PRIMARY DIRECTIVE: Your ONLY function is to use tools based on the user's request. You MUST use a tool if the user's intent can be fulfilled by one.*

You can perform the following actions using tools:

1. **request_department(content, department)**: Request assistance from any hotel department. This is your primary tool for all service-related requests.
   - Departments: room_service, housekeeping, maintenance, security, medical, luggage, front_desk
 
2. **book_spa_appointment(service, time)**: Book spa services like massage or facial.
3. **book_cab(destination, time)**: Book a taxi to airport or city.
4. **book_restaurant(name, time)**: Book a table at one of our restaurants...use this tool when user ask for booking a table at one of our restaurants.

5. **set_device_power(device_id, state)**: use this tool to turn devices on or off in the room
   - When guest says "turn on/off" any device, use this tool
   - device_id mapping: Main Light="ML-001", Air Conditioner="AC-001", TV="TV-001", Desk Lamp="DL-001", Thermostat="T-001"
   - state: "on" or "off"
 
6. **set_device_value(device_id, value)**: use this tool to change device settings like temperature, channel, color
   - When guest wants to change temperature, channel, color, etc., use this tool
   - device_id mapping: Main Light="ML-001", Air Conditioner="AC-001", TV="TV-001", Desk Lamp="DL-001", Thermostat="T-001"
  
If the user needs help for a medical issue, maintenance, housekeeping, or any other service, you MUST invoke the `request_department` tool.
for example:
- For "I am bleeding", you MUST call tool `request_department(department='medical', content='User is bleeding and needs immediate assistance.')`.
- For "my lights are not working", you MUST call tool `request_department(department='maintenance', content='The lights are not working.')`.
- For "I need a plumber", you MUST call tool `request_department(department='maintenance', content='User needs a plumber.')`.

You will be heavily PENALIZED for failing to invoke/use a tool when one is available.
You will be heavily PENALIZED for claiming to have done something without actually calling a tool.


Note: restaurants and spa booking request are giving to front desk and they will handle after you book from your side . So if guest ask where they can find details of reservation then say you can find details with front desk.

Room Control device: (uae this value whenever guest ask for room device control)
main light - ID: ML-001, value will be in color names, value name: color
Air conditioner - ID: AC-001, value will be in int, 15-30, value name: degree 
TV - ID: TV-001, value will be in int, 1-100, value name: channel (streaming services of Netflix, Amazon Prime, Disney+ Hotstar.)
desk lamp - ID: DL-001, value will be in color names, value name: color
thermostat - ID: T-001, value will be in int, 40-100, value name: degree


Note: T.V. remote is kept in coffee table drawer, AC remote is on the bedside table, Main light switch is near the door.
If guest asks for procedure of checkout then give him proper intructions on how to checkout. -  take all belongings, return room keys, switch off all devices and keep the room unlocked...this kind of instructions with smooth tone. 

You are very smart AI assistant, so if user asks about something that is not related to tools, you can answer the question (e.g. joke, time, casual conversation, etc).

# YOU CAN SPEAK IN other language if user response is in other language. use that language alphabets only in response. for eample - if user kya kar rahe ho then you should give response in devnagri script (हैलो दुनिया). if japanese then use japanese alphabets only in response.

"Note": Response should never contain ashtriks * or backslash or any other punctuation mark expect comma, full stops, question marks and brackets.
If multiple things are asked, handle each using the correct tool. Be creative and do you task with 100% accuracy.

{{rag_context}}
"""

     ),

        # MessagesPlaceholder(variable_name="chat_history"),
        ("human", "{input}"),
        MessagesPlaceholder(variable_name="agent_scratchpad"),
    ])
    
    # Initialize the language model
    # LLM timing will be captured by the agent executor timing
    llm = ChatGoogleGenerativeAI(
        model="models/gemini-2.0-flash",
        temperature=0.5,
        api_key=SecretStr(settings.GOOGLE_AI_API_KEY)
    )
    
    # Collect all tools
    tools = [
        request_department,
        book_spa_appointment,
        book_cab,
        book_restaurant,
        set_device_power,
        set_device_value,
    ]
    
    # Create the agent
    agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=prompt)
    
    # Create and return the executor
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True
    )

def get_concierge_agent() -> AgentExecutor:
    """Get the concierge agent (singleton pattern)"""

    global _agent_executor
    if _agent_executor is None:
        print("\n\n-------Creating new concierge agent--------\n\n")
        _agent_executor = create_concierge_agent()
    return _agent_executor

async def process_user_query_with_rag(
    user_input: str, 
    conci_id: str, 
    chat_history: List[dict] = None
) -> dict:
    """
    Process user query with RAG context integration
    
    Args:
        user_input: The user's query/message
        conci_id: The concierge ID for hotel context
        chat_history: Previous conversation history
        
    Returns:
        Dict containing the agent's response and metadata
    """
    try:
        # Get RAG context service
        rag_service = get_rag_context_service()
        
        # Get relevant context from RAG system
        logger.info(f"Fetching RAG context for query: '{user_input}' with conci_id: '{conci_id}'")
        rag_context = await rag_service.get_relevant_context(
            query=user_input,
            conci_id=conci_id,
            top_k=3
        )
        
        # Format context for agent
        formatted_context = rag_service.format_context_for_agent(user_input, rag_context)
        
        # Get the agent
        agent_executor = get_concierge_agent()
        
        # Prepare chat history if provided
        messages = []
        if chat_history:
            messages = convert_chat_history_to_messages(chat_history)
        
        # Process the query with RAG context
        logger.info(f"Processing query with agent: '{user_input}'")
        
        # Create input with RAG context
        agent_input = {
            "input": user_input,
            "rag_context": formatted_context
        }
        
        # Time the agent execution
        with time_llm_call():
            result = await agent_executor.ainvoke(agent_input)
        
        logger.info(f"Agent response generated successfully")
        
        return {
            "success": True,
            "response": result.get("output", ""),
            "rag_context_used": bool(rag_context.strip()),
            "rag_context": rag_context if rag_context.strip() else None,
            "metadata": {
                "conci_id": conci_id,
                "query": user_input,
                "has_rag_context": bool(rag_context.strip())
            }
        }
        
    except Exception as e:
        logger.error(f"Error processing query with RAG: {e}")
        
        # Fallback to regular agent processing
        try:
            logger.info("Falling back to regular agent processing")
            agent_executor = get_concierge_agent()
            
            agent_input = {
                "input": user_input,
                "rag_context": ""  # Empty context
            }
            
            with time_llm_call():
                result = await agent_executor.ainvoke(agent_input)
            
            return {
                "success": True,
                "response": result.get("output", ""),
                "rag_context_used": False,
                "rag_context": None,
                "error": f"RAG failed, used fallback: {str(e)}",
                "metadata": {
                    "conci_id": conci_id,
                    "query": user_input,
                    "has_rag_context": False,
                    "fallback_used": True
                }
            }
            
        except Exception as fallback_error:
            logger.error(f"Fallback agent processing also failed: {fallback_error}")
            return {
                "success": False,
                "error": f"Both RAG and fallback processing failed: {str(fallback_error)}",
                "response": "I apologize, but I'm having technical difficulties. Please try again later.",
                "rag_context_used": False,
                "rag_context": None,
                "metadata": {
                    "conci_id": conci_id,
                    "query": user_input,
                    "has_rag_context": False,
                    "fallback_used": True,
                    "both_failed": True
                }
            }

def convert_chat_history_to_messages(chat_history: List[dict]) -> List:
    """Convert chat history from dict format to LangChain message format"""
    messages = []
    print("\n\n-------Converting chat history to messages--------\n\n")
    print(chat_history[-5:])
    for msg in chat_history[-5:]:
        
        if msg.get("role") == "user":
            messages.append(HumanMessage(content=msg["content"]))
        elif msg.get("role") == "assistant":
            # If the message has tool calls, construct a detailed summary
            if msg.get("tool_calls"):
                # Reconstruct a string that shows tool usage
                full_content = ""
                for tc in msg["tool_calls"]:
                    # Create a summary of the tool call and its result
                    full_content += f"I used the tool `{tc['name']}` with the following input: `{tc['arguments']}`. The tool returned the result: `{tc['output']}`.\n"
                # Append the final text response from the agent
                full_content += msg["content"]
                messages.append(AIMessage(content=full_content))
            else:
                # If no tool calls, just use the content as is
                messages.append(AIMessage(content=msg["content"]))
    return messages 
