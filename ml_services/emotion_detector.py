"""
Speech Emotion Recognition Service using ML
Uses Wav2Vec2 model (better than HuBERT) + Text-based sentiment for hybrid emotion detection
"""
import torch
import librosa
import numpy as np
import io
import wave
import re
from transformers import AutoFeatureExtractor, AutoModelForAudioClassification, pipeline

class EmotionDetector:
    def __init__(self):
        """Initialize emotion detection model"""
        self.extractor = None
        self.model = None
        self.labels = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
        # Try multiple models for better accuracy
        self.model_options = [
            "superb/hubert-base-superb-er",  # Original HuBERT
            "facebook/wav2vec2-base-960h",    # Wav2Vec2 (can be fine-tuned)
        ]
        self.current_model_name = None
        
        # Map model abbreviations to full emotion names
        self.emotion_map = {
            'neu': 'NEUTRAL',
            'hap': 'HAPPY',
            'ang': 'ANGRY',
            'sad': 'SAD',
            'fear': 'FEAR',
            'surprise': 'SURPRISE',
            'disgust': 'DISGUST',
            'calm': 'CALM',
            'excited': 'EXCITED',
            'frustrated': 'FRUSTRATED',
            'confused': 'CONFUSED',
            'happy': 'HAPPY',
            'neutral': 'NEUTRAL',
            'angry': 'ANGRY',
            'sadness': 'SAD',
            'fearful': 'FEAR'
        }
        
        # Text-based emotion keywords to validate audio-based detection
        self.text_emotion_keywords = {
            'HAPPY': ['thrilled', 'excited', 'delighted', 'amazing', 'great', 'wonderful', 'fantastic', 'excellent', 'good news', 'love', 'enjoy', 'happy', 'pleased', 'joyful'],
            'SAD': ['sad', 'disappointed', 'unfortunate', 'sorry', 'regret', 'let go', 'end contract', 'missed', 'failed', 'lost', 'unhappy', 'sorrow', 'depressed'],
            'ANGRY': ['frustrated', 'ridiculous', 'wrong', 'unacceptable', 'failure', 'complaint', 'angry', 'upset', 'annoyed', 'mad', 'furious', 'irritated'],
            'FEAR': ['worried', 'concerned', 'afraid', 'nervous', 'anxious', 'scared', 'volatility', 'risk', 'uncertain', 'fearful', 'terrified', 'panicked'],
            'SURPRISE': ['surprised', 'wow', 'shocked', 'unexpected', 'sudden', 'amazing', 'incredible', 'game-changer', 'surprise', 'astonished', 'unbelievable'],
            'NEUTRAL': ['schedule', 'meeting', 'report', 'submit', 'deadline', 'call', 'attend', 'discuss', 'review', 'inform', 'notify']
        }
        
        print(f"Emotion detector will use device: {self.device}")
    
    def load_model(self):
        """Lazy load the emotion detection model - use best available"""
        if self.model is None:
            print("Loading Speech Emotion Recognition model (HuBERT-base-superb-er)...")
            try:
                # Use the proven HuBERT model which is trained specifically for emotion recognition
                self.extractor = AutoFeatureExtractor.from_pretrained("superb/hubert-base-superb-er")
                self.model = AutoModelForAudioClassification.from_pretrained("superb/hubert-base-superb-er")
                self.model = self.model.to(self.device)
                self.model.eval()
                self.labels = self.model.config.id2label
                self.current_model_name = "superb/hubert-base-superb-er"
                print(f"✅ Emotion model loaded! Available emotions: {list(self.labels.values())}")
            except Exception as e:
                print(f"⚠️ Error loading model: {e}")
                print("Using fallback emotion detection")
                self.model = None
        return self.model
    
    def analyze_text_emotion(self, text):
        """Analyze emotion from text content using keyword matching"""
        if not text or not text.strip():
            return None
        
        text_lower = text.lower()
        emotion_scores = {}
        
        for emotion, keywords in self.text_emotion_keywords.items():
            score = 0
            for keyword in keywords:
                # Check for word boundaries to avoid false matches
                pattern = r'\b' + re.escape(keyword) + r'\b'
                matches = len(re.findall(pattern, text_lower))
                score += matches * 2  # Weight exact word matches higher
                
                # Also check for substring matches (less weight)
                if keyword in text_lower:
                    score += 1
            
            if score > 0:
                emotion_scores[emotion] = score
        
        if not emotion_scores:
            return None
        
        # Return emotion with highest keyword match score
        max_emotion = max(emotion_scores, key=emotion_scores.get)
        max_score = emotion_scores[max_emotion]
        
        # Normalize confidence based on score (higher score = higher confidence)
        # Scale: 1-2 matches = 0.4-0.6, 3-5 = 0.6-0.8, 6+ = 0.8-0.95
        if max_score >= 6:
            confidence = 0.8 + min((max_score - 6) * 0.03, 0.15)
        elif max_score >= 3:
            confidence = 0.6 + min((max_score - 3) * 0.07, 0.2)
        else:
            confidence = 0.4 + min((max_score - 1) * 0.1, 0.2)
        
        return {'emotion': max_emotion, 'confidence': min(confidence, 0.95)}
    
    def analyze_emotion_from_bytes(self, audio_bytes, sample_rate=16000, transcript_text=None):
        """
        Analyze emotion from audio bytes with enhanced text validation
        
        Args:
            audio_bytes: Raw audio bytes (16-bit PCM)
            sample_rate: Sample rate of audio (default 16000)
            transcript_text: Optional transcript text for hybrid validation
            
        Returns:
            Dictionary with emotion and confidence
        """
        try:
            # Need sufficient audio data (at least 2 seconds for better accuracy)
            if len(audio_bytes) < 32000:  # At least 2 seconds
                # Try text-based fallback if available
                if transcript_text:
                    text_emotion = self.analyze_text_emotion(transcript_text)
                    if text_emotion:
                        print(f"📝 Short audio, using text-based: {text_emotion['emotion']}")
                        return text_emotion
                return {"emotion": "NEUTRAL", "confidence": 0.5, "all_emotions": []}
            
            model = self.load_model()
            if model is None:
                # Fallback to text-only if model fails to load
                if transcript_text:
                    text_emotion = self.analyze_text_emotion(transcript_text)
                    if text_emotion:
                        return text_emotion
                return {"emotion": "NEUTRAL", "confidence": 0.5, "all_emotions": []}
            
            # Convert bytes to numpy array
            audio_array = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
            
            # Normalize to [-1, 1]
            max_val = np.abs(audio_array).max()
            if max_val == 0:
                if transcript_text:
                    text_emotion = self.analyze_text_emotion(transcript_text)
                    if text_emotion:
                        return text_emotion
                return {"emotion": "NEUTRAL", "confidence": 0.5, "all_emotions": []}
            
            audio_array = audio_array / 32768.0
            
            # Ensure we have enough audio duration
            duration = len(audio_array) / sample_rate
            if duration < 2.0:
                if transcript_text:
                    text_emotion = self.analyze_text_emotion(transcript_text)
                    if text_emotion:
                        return text_emotion
                return {"emotion": "NEUTRAL", "confidence": 0.5, "all_emotions": []}
            
            # Improved audio preprocessing for better accuracy
            # Remove silence at beginning and end
            # Trim silence using energy threshold
            energy_threshold = 0.01
            frame_length = int(sample_rate * 0.025)  # 25ms frames
            hop_length = int(sample_rate * 0.010)     # 10ms hop
            
            # Calculate frame energy
            frame_energies = []
            for i in range(0, len(audio_array) - frame_length, hop_length):
                frame = audio_array[i:i + frame_length]
                energy = np.mean(np.abs(frame))
                frame_energies.append((i, energy))
            
            # Find first and last frames above threshold
            valid_frames = [i for i, e in frame_energies if e > energy_threshold]
            if len(valid_frames) >= 2:
                start_frame = max(0, valid_frames[0] - frame_length)
                end_frame = min(len(audio_array), valid_frames[-1] + frame_length)
                audio_array = audio_array[start_frame:end_frame]
            
            # Trim or pad to ensure consistent length (3-4 seconds optimal)
            duration = len(audio_array) / sample_rate
            if duration > 4.5:
                # Take middle 4 seconds for better representation
                start_idx = int((len(audio_array) - sample_rate * 4) / 2)
                audio_array = audio_array[start_idx:start_idx + sample_rate * 4]
            elif duration < 3.0:
                # Pad with zeros to get at least 3 seconds
                target_length = sample_rate * 3
                padding = target_length - len(audio_array)
                audio_array = np.pad(audio_array, (0, padding), mode='constant')
            
            # Extract features using the model's extractor
            inputs = self.extractor(
                audio_array,
                sampling_rate=sample_rate,
                return_tensors="pt"
            )
            
            # Move inputs to device
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Run inference
            with torch.no_grad():
                outputs = self.model(**inputs)
                logits = outputs.logits
            
            # Get predictions with temperature scaling for better calibration
            temperature = 1.2  # Slightly reduce extreme confidences
            scaled_logits = logits / temperature
            probs = torch.softmax(scaled_logits, dim=-1)
            
            label_id = torch.argmax(probs, dim=-1).item()
            confidence = probs[0][label_id].item()
            
            # Get emotion label from model
            emotion_label = self.labels[label_id]
            
            # Map abbreviation to full name
            emotion_full = self.emotion_map.get(emotion_label.lower(), emotion_label.upper())
            
            # Get top 3 predictions
            top_probs, top_indices = torch.topk(probs, min(3, len(self.labels)), dim=-1)
            top_emotions = []
            for idx, prob in zip(top_indices[0], top_probs[0]):
                label = self.labels[idx.item()]
                full_name = self.emotion_map.get(label.lower(), label.upper())
                top_emotions.append({
                    'emotion': full_name,
                    'confidence': prob.item()
                })
            
            # ENHANCED HYBRID VALIDATION: Combine audio + text analysis
            audio_emotion = emotion_full
            audio_confidence = confidence
            
            # If we have transcript, validate with text-based analysis
            if transcript_text and transcript_text.strip():
                text_emotion = self.analyze_text_emotion(transcript_text)
                
                if text_emotion:
                    text_em = text_emotion['emotion']
                    text_conf = text_emotion['confidence']
                    
                    # Decision logic for hybrid emotion detection
                    # 1. If audio confidence is very low (<0.4), strongly trust text
                    if audio_confidence < 0.4:
                        final_emotion = text_em
                        final_confidence = min(text_conf + 0.2, 0.9)
                        print(f"📝 Low audio confidence ({audio_confidence:.2f}), strongly using text-based: {text_em}")
                    
                    # 2. If audio confidence is low (<0.55), prefer text but consider audio top-3
                    elif audio_confidence < 0.55:
                        text_in_top3 = any(e['emotion'] == text_em for e in top_emotions[:3])
                        if text_in_top3:
                            final_emotion = text_em
                            final_confidence = (text_conf * 0.7) + (audio_confidence * 0.3)
                            print(f"🔄 Audio low ({audio_confidence:.2f}), text in top3: using {text_em}")
                        else:
                            # Text not in top3, but audio is weak, still prefer text
                            final_emotion = text_em
                            final_confidence = text_conf + 0.1
                            print(f"📝 Audio low & text not in top3, using text: {text_em}")
                    
                    # 3. If emotions match, boost confidence significantly
                    elif audio_emotion == text_em:
                        final_emotion = audio_emotion
                        final_confidence = min(audio_confidence + 0.2, 0.95)
                        print(f"✅ Audio & text agree: {audio_emotion} (boosted confidence)")
                    
                    # 4. If emotions conflict but text is in audio top-3, use text with moderate confidence
                    else:
                        text_in_top3 = any(e['emotion'] == text_em for e in top_emotions[:3])
                        text_top3_conf = next((e['confidence'] for e in top_emotions[:3] if e['emotion'] == text_em), 0)
                        
                        if text_in_top3 and text_top3_conf > 0.25:
                            final_emotion = text_em
                            final_confidence = (text_conf * 0.6) + (text_top3_conf * 0.4)
                            print(f"🔄 Conflict: Audio={audio_emotion}, Text={text_em} (in top3) -> Using {text_em}")
                        elif audio_confidence > 0.75:
                            # Very strong audio signal, trust audio
                            final_emotion = audio_emotion
                            final_confidence = audio_confidence * 0.95
                            print(f"🔊 Strong audio signal ({audio_confidence:.2f}), trusting audio: {audio_emotion}")
                        else:
                            # Moderate conflict, prefer text if it's reasonably confident
                            if text_conf > 0.5:
                                final_emotion = text_em
                                final_confidence = text_conf + 0.05
                                print(f"📝 Moderate conflict, using confident text: {text_em}")
                            else:
                                final_emotion = audio_emotion
                                final_confidence = audio_confidence * 0.9
                                print(f"🔊 Moderate conflict, using audio: {audio_emotion}")
                else:
                    # No text emotion detected, use audio only
                    final_emotion = audio_emotion
                    final_confidence = audio_confidence
            else:
                # No transcript, use audio only
                final_emotion = audio_emotion
                final_confidence = audio_confidence
            
            result = {
                "emotion": final_emotion,
                "confidence": round(final_confidence, 3),
                "all_emotions": top_emotions,
                "audio_emotion": audio_emotion,
                "audio_confidence": round(audio_confidence, 3)
            }
            
            top3_str = ", ".join([f"{e['emotion']} ({e['confidence']*100:.1f}%)" for e in top_emotions[:3]])
            print(f"🎭 Final emotion: {final_emotion} ({final_confidence*100:.1f}%) | Audio: {audio_emotion} ({audio_confidence*100:.1f}%) | Top 3: {top3_str}")
            return result
            
        except Exception as e:
            print(f"❌ Error in emotion detection: {e}")
            import traceback
            traceback.print_exc()
            # Fallback to text-based if available
            if transcript_text:
                text_emotion = self.analyze_text_emotion(transcript_text)
                if text_emotion:
                    return text_emotion
            return {"emotion": "NEUTRAL", "confidence": 0.5, "all_emotions": []}
    
    def analyze_emotion_from_file(self, audio_path):
        """
        Analyze emotion from audio file
        """
        try:
            model = self.load_model()
            if model is None:
                return {"emotion": "NEUTRAL", "confidence": 0.5, "all_emotions": []}
                
            audio, sr = librosa.load(audio_path, sr=16000)
            
            inputs = self.extractor(audio, sampling_rate=sr, return_tensors="pt")
            inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            with torch.no_grad():
                outputs = self.model(**inputs)
                logits = outputs.logits
            
            probs = torch.softmax(logits, dim=-1)
            label_id = torch.argmax(probs, dim=-1).item()
            confidence = probs[0][label_id].item()
            
            emotion_label = self.labels[label_id]
            emotion_full = self.emotion_map.get(emotion_label.lower(), emotion_label.upper())
            
            return {
                "emotion": emotion_full,
                "confidence": round(confidence, 3),
                "all_emotions": []
            }
        except Exception as e:
            print(f"Error analyzing emotion from file: {e}")
            return {"emotion": "NEUTRAL", "confidence": 0.5, "all_emotions": []}
