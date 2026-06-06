"""
ML-based Sentiment Analysis Service
Uses transformer models for real-time sentiment analysis
"""
from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
import torch

class SentimentAnalyzer:
    def __init__(self, model_name="cardiffnlp/twitter-roberta-base-sentiment-latest"):
        """
        Initialize sentiment analysis model
        
        Args:
            model_name: HuggingFace model for sentiment analysis
        """
        self.device = 0 if torch.cuda.is_available() else -1
        try:
            self.sentiment_pipeline = pipeline(
                "sentiment-analysis",
                model=model_name,
                device=self.device,
                return_all_scores=True
            )
        except Exception as e:
            print(f"Error loading sentiment model: {e}")
            print("Falling back to default model...")
            self.sentiment_pipeline = pipeline(
                "sentiment-analysis",
                device=self.device,
                return_all_scores=True
            )
    
    def analyze(self, text: str) -> dict:
        """
        Analyze sentiment of input text
        
        Args:
            text: Input text to analyze
            
        Returns:
            dict with sentiment label, score, and confidence
        """
        if not text or not text.strip():
            return {
                "sentiment": "NEUTRAL",
                "score": 0.5,
                "confidence": 0.0,
                "details": {}
            }
        
        try:
            results = self.sentiment_pipeline(text[:512])  # Limit to 512 tokens
            if isinstance(results, list) and len(results) > 0:
                result = results[0]
                
                # If return_all_scores is True, get the highest score
                if isinstance(result, list):
                    result = max(result, key=lambda x: x['score'])
                
                label = result['label'].upper()
                score = result['score']
                
                # Normalize labels to standard format
                if 'POSITIVE' in label or 'POS' in label:
                    normalized_label = "POSITIVE"
                elif 'NEGATIVE' in label or 'NEG' in label:
                    normalized_label = "NEGATIVE"
                else:
                    normalized_label = "NEUTRAL"
                
                return {
                    "sentiment": normalized_label,
                    "score": score,
                    "confidence": score,
                    "details": result
                }
            else:
                return {
                    "sentiment": "NEUTRAL",
                    "score": 0.5,
                    "confidence": 0.0,
                    "details": {}
                }
        except Exception as e:
            print(f"Error in sentiment analysis: {e}")
            return {
                "sentiment": "NEUTRAL",
                "score": 0.5,
                "confidence": 0.0,
                "error": str(e)
            }
    
    def analyze_streaming(self, text_chunks: list) -> dict:
        """
        Analyze sentiment for streaming text chunks (real-time analysis)
        
        Args:
            text_chunks: List of text chunks to analyze
            
        Returns:
            Aggregated sentiment analysis
        """
        if not text_chunks:
            return self.analyze("")
        
        # Combine chunks for analysis
        combined_text = " ".join(text_chunks)
        return self.analyze(combined_text)

