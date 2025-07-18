from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from pydantic import SecretStr
from app.config.settings import settings
from datetime import datetime
import logging
from typing import Dict, Any, Optional

class MoodAnalysis:
    """Class to analyze guest mood from messages"""
    
    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model="models/gemini-2.0-flash",
            temperature=0.0,
            api_key=SecretStr(settings.GOOGLE_AI_API_KEY)
        )
        
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """
You are a mood analysis expert for hotel guest interactions. Analyze the given message and provide:
1. Emotion: happy, sad, angry, frustrated, neutral, excited, annoyed, upset, grateful, pain
2. Sentiment: positive, negative, neutral
3. Mood Score: 0-10 scale (0=very negative, 10=very positive)

CRITICAL RULES - ALWAYS FOLLOW THESE:
POSITIVE EMOTIONS (high mood score 8-10):
- "love you", "love this", "love it" = happy emotion, positive sentiment, mood score 9-10
- "amazing", "wonderful", "fantastic", "great" = excited emotion, positive sentiment, mood score 8-10
- "thank you", "thanks", "appreciate" = grateful emotion, positive sentiment, mood score 8-9
- "perfect", "excellent", "best" = happy emotion, positive sentiment, mood score 9-10

NEGATIVE EMOTIONS (low mood score 0-3):
- "angry", "mad", "furious", "really angry" = angry emotion, negative sentiment, mood score 0-2
- "not satisfied", "dissatisfied", "fuck", "unhappy", "complaining" = frustrated emotion, negative sentiment, mood score 1-3
- "terrible", "awful", "bad", "worst" = angry emotion, negative sentiment, mood score 0-2
- "hate", "dislike", "upset" = angry/upset emotion, negative sentiment, mood score 0-2
- "pain", "hurting", "sick" = pain emotion, negative sentiment, mood score 0-2

NEUTRAL EMOTIONS (medium mood score 4-6):
- "okay", "fine", "alright" = neutral emotion, neutral sentiment, mood score 4-6
- "I'm good" = neutral emotion, neutral sentiment, mood score 5-6

IMPORTANT: If the message contains words like "angry", "mad", "furious", "not satisfied", "terrible", "hate", "pain" - it MUST be classified as negative sentiment with low mood score (0-3).

Return ONLY a JSON object with these exact keys:
{{
    "emotion": "emotion_name",
    "sentiment": "positive/negative/neutral", 
    "mood_score": number_between_0_and_10
}}

Be very sensitive to negative emotions. "I am really angry" should be angry emotion, negative sentiment, mood score 0-2.
"""),
            ("human", "{message}")
        ])
    
    async def analyze_mood(self, message: str) -> Dict[str, Any]:
        """
        Analyze the mood of a guest message
        
        Args:
            message: The guest's message to analyze
            
        Returns:
            Dictionary with emotion, sentiment, and mood_score
        """
        try:
            logging.info(f"[MOOD] Starting mood analysis for message: '{message}'")
            
            # Create the chain
            chain = self.prompt | self.llm
            
            # Get response
            response = await chain.ainvoke({"message": message})
            
            logging.info(f"[MOOD] Raw LLM response: {response.content}")
            
            # Parse the response (should be JSON)
            import json
            try:
                # Try to extract JSON from the response
                content = response.content
                if isinstance(content, str):
                    # Find JSON in the response
                    start_idx = content.find('{')
                    end_idx = content.rfind('}') + 1
                    if start_idx != -1 and end_idx != 0:
                        json_str = content[start_idx:end_idx]
                        result = json.loads(json_str)
                        logging.info(f"[MOOD] Parsed JSON result: {result}")
                    else:
                        # Fallback parsing
                        result = self._parse_fallback(content)
                        logging.info(f"[MOOD] Fallback parsing result: {result}")
                else:
                    result = self._parse_fallback(str(content))
                    logging.info(f"[MOOD] String fallback result: {result}")
                
                # Validate the result
                if not all(key in result for key in ['emotion', 'sentiment', 'mood_score']):
                    logging.error(f"[MOOD] Missing required keys in mood analysis: {result}")
                    raise ValueError("Missing required keys in mood analysis")
                
                # Ensure mood_score is a number between 0-10
                mood_score = float(result['mood_score'])
                if mood_score < 0:
                    mood_score = 0
                elif mood_score > 10:
                    mood_score = 10
                result['mood_score'] = mood_score
                
                logging.info(f"[MOOD] Final mood analysis: {result}")
                return result
                
            except json.JSONDecodeError as e:
                logging.error(f"[MOOD] Failed to parse mood analysis JSON: {e}")
                logging.error(f"[MOOD] Raw content was: {response.content}")
                return self._get_default_mood()
                
        except Exception as e:
            logging.error(f"[MOOD] Error in mood analysis: {e}")
            return self._get_default_mood()
    
    def analyze_mood_sync(self, message: str) -> Dict[str, Any]:
        """
        Analyze the mood of a guest message synchronously (for use in threads)
        
        Args:
            message: The guest's message to analyze
            
        Returns:
            Dictionary with emotion, sentiment, and mood_score
        """
        try:
            logging.info(f"[MOOD] Starting synchronous mood analysis for message: '{message}'")
            
            # Create the chain
            chain = self.prompt | self.llm
            
            # Get response synchronously
            response = chain.invoke({"message": message})
            
            logging.info(f"[MOOD] Raw LLM response: {response.content}")
            
            # Parse the response (should be JSON)
            import json
            try:
                # Try to extract JSON from the response
                content = response.content
                if isinstance(content, str):
                    # Find JSON in the response
                    start_idx = content.find('{')
                    end_idx = content.rfind('}') + 1
                    if start_idx != -1 and end_idx != 0:
                        json_str = content[start_idx:end_idx]
                        result = json.loads(json_str)
                        logging.info(f"[MOOD] Parsed JSON result: {result}")
                    else:
                        # Fallback parsing
                        result = self._parse_fallback(content)
                        logging.info(f"[MOOD] Fallback parsing result: {result}")
                else:
                    result = self._parse_fallback(str(content))
                    logging.info(f"[MOOD] String fallback result: {result}")
                
                # Validate the result
                if not all(key in result for key in ['emotion', 'sentiment', 'mood_score']):
                    logging.error(f"[MOOD] Missing required keys in mood analysis: {result}")
                    raise ValueError("Missing required keys in mood analysis")
                
                # Ensure mood_score is a number between 0-10
                mood_score = float(result['mood_score'])
                if mood_score < 0:
                    mood_score = 0
                elif mood_score > 10:
                    mood_score = 10
                result['mood_score'] = mood_score
                
                logging.info(f"[MOOD] Final mood analysis: {result}")
                return result
                
            except json.JSONDecodeError as e:
                logging.error(f"[MOOD] Failed to parse mood analysis JSON: {e}")
                logging.error(f"[MOOD] Raw content was: {response.content}")
                return self._get_default_mood()
                
        except Exception as e:
            logging.error(f"[MOOD] Error in synchronous mood analysis: {e}")
            return self._get_default_mood()
    
    def _parse_fallback(self, content: str) -> Dict[str, Any]:
        """Fallback parsing if JSON parsing fails"""
        import re
        
        # Try to extract emotion
        emotion_match = re.search(r'"emotion":\s*"([^"]+)"', content)
        emotion = emotion_match.group(1) if emotion_match else "neutral"
        
        # Try to extract sentiment
        sentiment_match = re.search(r'"sentiment":\s*"([^"]+)"', content)
        sentiment = sentiment_match.group(1) if sentiment_match else "neutral"
        
        # Try to extract mood score
        score_match = re.search(r'"mood_score":\s*(\d+(?:\.\d+)?)', content)
        mood_score = float(score_match.group(1)) if score_match else 5.0
        
        return {
            "emotion": emotion,
            "sentiment": sentiment,
            "mood_score": mood_score
        }
    
    def _get_default_mood(self) -> Dict[str, Any]:
        """Return default mood analysis when parsing fails"""
        return {
            "emotion": "neutral",
            "sentiment": "neutral", 
            "mood_score": 5.0
        }

# Global mood analyzer instance
_mood_analyzer: Optional[MoodAnalysis] = None

def get_mood_analyzer() -> MoodAnalysis:
    """Get the mood analyzer (singleton pattern)"""
    global _mood_analyzer
    if _mood_analyzer is None:
        _mood_analyzer = MoodAnalysis()
    return _mood_analyzer 