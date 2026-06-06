"""
Whisper-based Speech-to-Text Service using ML
"""
import whisper
import torch
import numpy as np
import io
import wave
import re

class WhisperTranscriber:
    def __init__(self, model_size="base"):
        """
        Initialize Whisper model
        
        Args:
            model_size: Whisper model size (tiny, base, small, medium, large)
        """
        self.model_size = model_size
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"Whisper will use device: {self.device}")
    
    def load_model(self):
        """Lazy load the Whisper model"""
        if self.model is None:
            print(f"Loading Whisper model ({self.model_size})...")
            self.model = whisper.load_model(self.model_size, device=self.device)
            print("Whisper model loaded successfully!")
        return self.model
    
    def transcribe_audio_bytes(self, audio_bytes, sample_rate=16000):
        """
        Transcribe audio bytes to text
        
        Args:
            audio_bytes: Raw audio bytes (16-bit PCM)
            sample_rate: Sample rate of audio (default 16000)
            
        Returns:
            Transcribed text
        """
        try:
            # Need sufficient audio data (at least 3 seconds = 48000 samples * 2 bytes)
            min_bytes = 48000 * 2  # 3 seconds minimum for better accuracy
            if len(audio_bytes) < min_bytes:
                return ""
            
            model = self.load_model()
            
            # Convert bytes to numpy array (16-bit PCM)
            audio_array = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
            
            if len(audio_array) == 0:
                return ""
            
            # Normalize to [-1, 1] range
            max_val = np.abs(audio_array).max()
            if max_val == 0:
                return ""  # Silence
            
            audio_array = audio_array / 32768.0
            
            # Check duration - need enough audio for accurate transcription
            duration = len(audio_array) / sample_rate
            if duration < 2.0:  # At least 2 seconds for better accuracy
                return ""
            
            # Transcribe using Whisper with settings optimized for accuracy
            # Disabled condition_on_previous_text to prevent repeated segments
            # Removed initial_prompt to avoid business language bias that causes hallucinations
            # Slightly raised temperature to prevent truncation and overconfidence
            result = model.transcribe(
                audio_array,
                fp16=False,
                language="en",
                task="transcribe",
                verbose=False,
                condition_on_previous_text=False,  # Stops model from guessing continuity
                initial_prompt=None,  # Remove bias that causes filler phrases
                temperature=0.2,  # Small randomness prevents truncation and overconfidence
                no_speech_threshold=0.5,  # Better silence detection
                logprob_threshold=-1.2,  # Better accuracy threshold
                compression_ratio_threshold=2.4  # Better quality control
            )
            
            text = result.get("text", "").strip()
            # Only clean minimal whitespace, preserve all text
            if text:
                # Remove leading/trailing whitespace only
                text = text.strip()
                # Don't filter out short text - Whisper might produce valid short phrases
                if len(text) < 1:
                    return ""
                
                # Post-processing: Remove hallucinated filler phrases that Whisper sometimes adds
                # These are common hallucinations that don't exist in the actual speech
                hallucinated_phrases = [
                    "Keep objectives and expected outcomes.",
                    "Keep objectives and expected outcomes",
                    "Keep objectives",
                    "Keep the objectives",
                    "Keep the objectives and expected outcomes",
                ]
                
                for phrase in hallucinated_phrases:
                    text = text.replace(phrase, "")
                    text = text.replace(phrase.lower(), "")
                
                # Post-processing: Remove duplicated phrases FIRST (e.g., "is aligned on the key objectives and is aligned on the key objectives")
                # This detects when a phrase appears twice in the same transcription
                words = text.split()
                original_word_count = len(words)
                if len(words) > 5:
                    # Look for repeated phrases of 3-6 words
                    for phrase_len in range(6, 2, -1):
                        phrases = []
                        for i in range(len(words) - phrase_len + 1):
                            phrase = ' '.join(words[i:i+phrase_len]).lower()
                            phrases.append((phrase, i))
                        
                        # Find duplicates
                        seen_phrases = {}
                        found_dup = False
                        for phrase, pos in phrases:
                            if phrase in seen_phrases:
                                # Found duplicate phrase - remove the second occurrence
                                dup_pos = seen_phrases[phrase]
                                if pos > dup_pos:  # Remove later occurrence
                                    # Remove from words
                                    words = words[:pos] + words[pos+phrase_len:]
                                    found_dup = True
                                    break
                            else:
                                seen_phrases[phrase] = pos
                        
                        if found_dup:
                            break
                    
                    text = ' '.join(words)
                
                # Post-processing: Remove duplicated consecutive words (e.g., "the the", "and and", "outcomes outcomes")
                # This handles cases where Whisper repeats words within the same transcription
                # Also handles cases where phrase removal leaves duplicate words (e.g., "and and")
                text = re.sub(r'\b(\w+)\s+\1\b', r'\1', text, flags=re.IGNORECASE)
                
                # Clean up extra spaces that might result from regex replacement
                text = re.sub(r'\s+', ' ', text).strip()
            
            return text
        except Exception as e:
            print(f"❌ Whisper error: {e}")
            import traceback
            traceback.print_exc()
            return ""
    
    def transcribe_audio_file(self, audio_path):
        """
        Transcribe audio file to text
        
        Args:
            audio_path: Path to audio file
            
        Returns:
            Transcribed text
        """
        try:
            model = self.load_model()
            result = model.transcribe(audio_path, language="en", task="transcribe")
            return result.get("text", "").strip()
        except Exception as e:
            print(f"Error transcribing audio file: {e}")
            return ""
    
    def transcribe_streaming(self, audio_chunks):
        """
        Transcribe streaming audio chunks
        
        Args:
            audio_chunks: List of audio byte chunks
            
        Returns:
            Transcribed text
        """
        if not audio_chunks:
            return ""
        
        # Combine all chunks
        combined_audio = b''.join(audio_chunks)
        return self.transcribe_audio_bytes(combined_audio)

