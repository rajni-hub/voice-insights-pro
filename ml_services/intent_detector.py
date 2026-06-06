"""
ML-based Intent Detection Service
Uses transformer models to detect user intents from text
"""
from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
import torch
import re

class IntentDetector:
    def __init__(self):
        """
        Initialize intent detection model
        Uses zero-shot classification for flexible intent detection
        """
        self.device = 0 if torch.cuda.is_available() else -1
        
        # Common business intents
        self.intent_categories = [
            "question",
            "request",
            "complaint",
            "compliment",
            "information",
            "instruction",
            "meeting",
            "decision",
            "action_item",
            "follow_up",
            "scheduling",
            "problem_reporting",
            "suggestion",
            "agreement",
            "disagreement"
        ]
        
        try:
            self.classifier = pipeline(
                "zero-shot-classification",
                model="facebook/bart-large-mnli",
                device=self.device
            )
        except Exception as e:
            print(f"Error loading intent model: {e}")
            print("Falling back to default model...")
            self.classifier = pipeline(
                "zero-shot-classification",
                device=self.device
            )
    
    def detect(self, text: str, custom_categories: list = None) -> dict:
        """
        Detect intent from input text
        
        Args:
            text: Input text to analyze
            custom_categories: Optional custom intent categories
            
        Returns:
            dict with detected intent, confidence, and all scores
        """
        if not text or not text.strip():
            return {
                "intent": "UNKNOWN",
                "confidence": 0.0,
                "all_intents": {}
            }
        
        categories = custom_categories or self.intent_categories
        
        try:
            result = self.classifier(text[:512], categories)  # Limit to 512 tokens
            
            if result and 'labels' in result and 'scores' in result:
                # Get top 3 intents
                top_intents = {}
                for label, score in zip(result['labels'][:5], result['scores'][:5]):
                    top_intents[label] = round(score, 3)
                
                primary_intent = result['labels'][0]
                confidence = result['scores'][0]
                
                return {
                    "intent": primary_intent.upper().replace(" ", "_"),
                    "confidence": round(confidence, 3),
                    "all_intents": top_intents,
                    "raw_result": result
                }
            else:
                return {
                    "intent": "UNKNOWN",
                    "confidence": 0.0,
                    "all_intents": {}
                }
        except Exception as e:
            print(f"Error in intent detection: {e}")
            # Fallback to keyword-based detection
            return self._keyword_based_detection(text)
    
    def _keyword_based_detection(self, text: str) -> dict:
        """
        Fallback keyword-based intent detection
        """
        text_lower = text.lower()
        
        intent_keywords = {
            "QUESTION": ["what", "why", "how", "when", "where", "who", "which", "?"],
            "REQUEST": ["please", "can you", "could you", "would you", "need", "want"],
            "COMPLAINT": ["complaint", "issue", "problem", "wrong", "bad", "terrible"],
            "COMPLIMENT": ["good", "great", "excellent", "amazing", "wonderful", "perfect"],
            "MEETING": ["meeting", "schedule", "appointment", "call", "conference"],
            "ACTION_ITEM": ["todo", "action", "task", "follow up", "next steps"],
            "DECISION": ["decide", "decision", "choose", "select", "approve"],
            "AGREEMENT": ["agree", "yes", "correct", "right", "exactly", "sure"],
            "DISAGREEMENT": ["disagree", "no", "wrong", "incorrect", "don't think"]
        }
        
        scores = {}
        for intent, keywords in intent_keywords.items():
            matches = sum(1 for keyword in keywords if keyword in text_lower)
            if matches > 0:
                scores[intent] = min(matches / len(keywords), 1.0)
        
        if scores:
            primary_intent = max(scores.items(), key=lambda x: x[1])
            return {
                "intent": primary_intent[0],
                "confidence": round(primary_intent[1], 3),
                "all_intents": {k: round(v, 3) for k, v in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:5]}
            }
        else:
            return {
                "intent": "INFORMATION",
                "confidence": 0.5,
                "all_intents": {}
            }
    
    def detect_streaming(self, text_chunks: list, custom_categories: list = None) -> dict:
        """
        Detect intent for streaming text chunks (real-time analysis)
        
        Args:
            text_chunks: List of text chunks to analyze
            custom_categories: Optional custom intent categories
            
        Returns:
            Aggregated intent detection
        """
        if not text_chunks:
            return self.detect("", custom_categories)
        
        # Combine chunks for analysis
        combined_text = " ".join(text_chunks)
        return self.detect(combined_text, custom_categories)

