"""
Flask Web Application for Real-time Audio Sentiment Analysis and Intent Detection
Using ML: Whisper (Transcription), Transformers (Sentiment), BART (Intent)
"""
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
import base64
import json
import threading
import time
import re
from ml_services.whisper_transcriber import WhisperTranscriber
from ml_services.sentiment_analyzer import SentimentAnalyzer
from ml_services.intent_detector import IntentDetector
from ml_services.emotion_detector import EmotionDetector
from database import init_db, create_recording, update_recording, add_analysis_entry, get_all_recordings, get_recording_history, get_recording_by_id
from csv_updater import update_csv_for_recording, update_history_csv

app = Flask(__name__)
app.config['SECRET_KEY'] = 'ml-voice-analysis-secret-key-2024'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize ML models (lazy loading to avoid blocking startup)
whisper_transcriber = None
sentiment_analyzer = None
intent_detector = None
emotion_detector = None

def get_whisper_transcriber():
    global whisper_transcriber
    if whisper_transcriber is None:
        print("Initializing Whisper ML model...")
        whisper_transcriber = WhisperTranscriber(model_size="base")
        print("Whisper ready!")
    return whisper_transcriber

def get_sentiment_analyzer():
    global sentiment_analyzer
    if sentiment_analyzer is None:
        print("Loading Sentiment Analysis ML model (Transformers)...")
        sentiment_analyzer = SentimentAnalyzer()
        print("Sentiment model loaded!")
    return sentiment_analyzer

def get_intent_detector():
    global intent_detector
    if intent_detector is None:
        print("Loading Intent Detection ML model (BART)...")
        intent_detector = IntentDetector()
        print("Intent model loaded!")
    return intent_detector

def get_emotion_detector():
    global emotion_detector
    if emotion_detector is None:
        print("Loading Speech Emotion Recognition ML model (HuBERT)...")
        emotion_detector = EmotionDetector()
        print("Emotion model ready!")
    return emotion_detector

# Thread-safe queues for real-time processing
audio_chunks = []
audio_lock = threading.Lock()

# Store current session data
session_data = {
    'transcript': [],
    'sentiment_history': [],
    'intent_history': [],
    'is_recording': False,
    'timestamp_history': [],
    'current_recording_id': None  # ID of current recording session in database
}

# Initialize database on startup
init_db()

@app.route('/')
def index():
    """Render main page"""
    return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def analyze_text():
    """API endpoint for analyzing text"""
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No JSON data provided'}), 400
            
        text = data.get('text', '')
        
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        
        print(f"Analyzing text: {text[:50]}...")
        
        # Perform analysis (lazy load models if needed)
        sentiment_result = get_sentiment_analyzer().analyze(text)
        print(f"Sentiment result: {sentiment_result}")
        
        intent_result = get_intent_detector().detect(text)
        print(f"Intent result: {intent_result}")
        
        return jsonify({
            'sentiment': sentiment_result,
            'intent': intent_result,
            'text': text
        })
    except Exception as e:
        print(f"Error in analyze_text: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'ml_models': {
            'whisper': whisper_transcriber is not None,
            'sentiment': sentiment_analyzer is not None,
            'intent': intent_detector is not None,
            'emotion': emotion_detector is not None
        }
    })

@app.route('/api/recordings', methods=['GET'])
def get_recordings():
    """Get all stored recordings"""
    try:
        recordings = get_all_recordings()
        return jsonify({'recordings': recordings})
    except Exception as e:
        print(f"Error getting recordings: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/test', methods=['POST'])
def test_endpoint():
    """Test endpoint to verify server is responding"""
    data = request.json or {}
    return jsonify({
        'status': 'ok',
        'message': 'Server is working',
        'received': data
    })

@socketio.on('connect')
def handle_connect():
    """Handle WebSocket connection"""
    print('Client connected')
    emit('status', {'message': 'Connected to ML Analysis Server', 'status': 'connected'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle WebSocket disconnection"""
    print('Client disconnected')
    global session_data
    session_data['is_recording'] = False
    session_data['transcript'] = []
    session_data['sentiment_history'] = []
    session_data['intent_history'] = []
    session_data['timestamp_history'] = []

@socketio.on('start_recording')
def handle_start_recording():
    """Handle start recording event - creates a NEW recording session"""
    from datetime import datetime
    global session_data, audio_chunks
    print("🎙️ Start recording event received - creating NEW session")
    
    # Get start time when recording begins
    start_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Create a new recording in database with start_time
    recording_id = create_recording(start_time=start_time)
    
    # Reset session for NEW recording (start fresh, not continuation)
    session_data['is_recording'] = True
    session_data['transcript'] = []  # Start fresh transcript
    session_data['sentiment_history'] = []
    session_data['intent_history'] = []
    session_data['emotion_history'] = []
    session_data['timestamp_history'] = []
    session_data['current_recording_id'] = recording_id  # Store current recording ID
    session_data['recording_start_time'] = time.time()  # Track start time for heatmap
    
    with audio_lock:
        audio_chunks = []
    
    print(f"✅ NEW recording session started (ID: {recording_id}, start_time: {start_time}), ready for audio data")
    emit('status', {
        'message': 'New recording started - ML models ready',
        'status': 'recording',
        'recording_id': recording_id
    })

@socketio.on('stop_recording')
def handle_stop_recording():
    """Handle stop recording event - saves transcript to database"""
    global session_data, audio_chunks
    
    if not session_data.get('is_recording', False):
        return
    
    session_data['is_recording'] = False
    print("🛑 Stop recording event received")
    
    recording_id = session_data.get('current_recording_id')
    final_sentiment = None
    final_intent = None
    final_sentiment_score = None
    final_intent_score = None
    final_emotion = None
    final_emotion_score = None
    
    # Process final audio chunk if any remains
    processed_final = False
    with audio_lock:
        if audio_chunks and len(audio_chunks) >= 5:  # Only process if we have meaningful audio
            try:
                # Transcribe using Whisper
                transcriber = get_whisper_transcriber()
                combined_audio = b''.join(audio_chunks)
                
                # Check if we have enough audio bytes (at least 3 seconds)
                if len(combined_audio) < 48000:  # Less than 3 seconds at 16kHz
                    print("⚠️ Final audio chunk too short, skipping transcription")
                    processed_final = False
                else:
                    final_text = transcriber.transcribe_audio_bytes(combined_audio, sample_rate=16000)
                    
                    if final_text and final_text.strip():
                        # Check if this is significantly different from last transcript
                        transcript_list = session_data.get('transcript', [])
                        last_transcript = transcript_list[-1] if transcript_list else ""
                        final_text_stripped = final_text.strip().lower()
                        last_transcript_lower = last_transcript.lower() if last_transcript else ""
                        
                        # Check for overlap
                        should_add = True
                        if last_transcript_lower:
                            last_words = set(re.findall(r'\b\w+\b', last_transcript_lower))
                            new_words = set(re.findall(r'\b\w+\b', final_text_stripped))
                            if last_words and new_words:
                                overlap = len(last_words & new_words) / max(len(last_words), len(new_words))
                                if overlap > 0.75:  # More than 75% overlap = likely duplicate (increased from 0.7)
                                    print(f"⏭️ Skipping duplicate final transcription")
                                    should_add = False
                                else:
                                    # Check if text starts with last transcript (extract new part)
                                    # Check last 50 characters for better overlap detection
                                    if len(last_transcript_lower) > 50:
                                        if final_text_stripped.startswith(last_transcript_lower[-50:]):
                                            overlap_len = len(last_transcript_lower[-50:])
                                            if len(final_text_stripped) > overlap_len:
                                                final_text = final_text[overlap_len:].strip()
                                    elif len(last_transcript_lower) > 40:
                                        if final_text_stripped.startswith(last_transcript_lower[-40:]):
                                            overlap_len = len(last_transcript_lower[-40:])
                                            if len(final_text_stripped) > overlap_len:
                                                final_text = final_text[overlap_len:].strip()
                                    elif final_text_stripped.startswith(last_transcript_lower[-30:]):
                                        overlap_len = len(last_transcript_lower[-30:])
                                        if len(final_text_stripped) > overlap_len:
                                            final_text = final_text[overlap_len:].strip()
                                            
                        if should_add and final_text:
                            session_data['transcript'].append(final_text)
                            print(f"📝 Final chunk transcribed: '{final_text[:50]}...'")
                            
                            # Perform final analysis
                            sentiment_result = get_sentiment_analyzer().analyze(final_text)
                            intent_result = get_intent_detector().detect(final_text)
                            
                            final_sentiment = sentiment_result.get('sentiment', 'NEUTRAL')
                            final_sentiment_score = sentiment_result.get('confidence', 0.5)
                            final_intent = intent_result.get('intent', 'UNKNOWN')
                            final_intent_score = intent_result.get('confidence', 0.5)
                            
                            # Get emotion from audio chunk with text validation
                            try:
                                emotion_result = get_emotion_detector().analyze_emotion_from_bytes(
                                    combined_audio, 
                                    sample_rate=16000,
                                    transcript_text=final_text
                                )
                                final_emotion = emotion_result.get('emotion', 'NEUTRAL')
                                final_emotion_score = emotion_result.get('confidence', 0.5)
                            except Exception as e:
                                print(f"⚠️ Error getting final emotion: {e}")
                                final_emotion = 'NEUTRAL'
                                final_emotion_score = 0.5
                            
                            processed_final = True
                            
                            # Update history
                            timestamp = time.time()
                            session_data['sentiment_history'].append({
                                'sentiment': final_sentiment,
                                'score': final_sentiment_score,
                                'timestamp': timestamp
                            })
                            session_data['intent_history'].append({
                                'intent': final_intent,
                                'score': final_intent_score,
                                'timestamp': timestamp
                            })
                            if 'emotion_history' not in session_data:
                                session_data['emotion_history'] = []
                            session_data['emotion_history'].append({
                                'emotion': final_emotion,
                                'score': final_emotion_score,
                                'timestamp': timestamp
                            })
                            session_data['timestamp_history'].append(timestamp)
                            
                            # Store final analysis in database
                            recording_id = session_data.get('current_recording_id')
                            if recording_id:
                                try:
                                    add_analysis_entry(
                                        recording_id,
                                        final_text,
                                        final_sentiment,
                                        final_sentiment_score,
                                        final_intent,
                                        final_intent_score,
                                        final_emotion,
                                        final_emotion_score,
                                        timestamp
                                    )
                                    print(f"💾 Saved final analysis entry with emotion")
                                except Exception as e:
                                    print(f"⚠️ Error storing final analysis: {e}")
                        else:
                            processed_final = False
                    else:
                        processed_final = False
            except Exception as e:
                print(f"⚠️ Error processing final audio chunk: {e}")
                import traceback
                traceback.print_exc()
                processed_final = False
        
        # Clear chunks for next session
        audio_chunks = []
    
    # Get final sentiment/intent/emotion from last entry if not processed from final chunk
    if not processed_final:
        if session_data.get('sentiment_history'):
            last_sentiment = session_data['sentiment_history'][-1]
            final_sentiment = last_sentiment.get('sentiment')
            final_sentiment_score = last_sentiment.get('score')
        
        if session_data.get('intent_history'):
            last_intent = session_data['intent_history'][-1]
            final_intent = last_intent.get('intent')
            final_intent_score = last_intent.get('score')
        
        if session_data.get('emotion_history'):
            last_emotion = session_data['emotion_history'][-1]
            final_emotion = last_emotion.get('emotion')
            final_emotion_score = last_emotion.get('score')
    
    # Save complete recording to database
    if recording_id:
        try:
            from datetime import datetime
            from csv_updater import remove_repeated_phrases
            
            full_transcript = " ".join(session_data.get('transcript', []))
            # Clean up repeated phrases before saving (but preserve all valid text)
            if full_transcript:
                # Only apply deduplication if transcript is long enough (avoid removing valid short transcripts)
                # Use a more conservative threshold to avoid removing valid content
                if len(full_transcript.split()) > 15:
                    full_transcript = remove_repeated_phrases(full_transcript)
            
            end_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Update recording in database with complete transcript, final analysis, and end_time
            update_recording(
                recording_id,
                transcript=session_data['transcript'][-1] if session_data.get('transcript') else "",
                full_transcript=full_transcript,
                sentiment=final_sentiment,
                sentiment_score=final_sentiment_score,
                intent=final_intent,
                intent_score=final_intent_score,
                emotion=final_emotion,
                emotion_score=final_emotion_score,
                end_time=end_time
            )
            
            # Update CSV in real-time
            try:
                update_csv_for_recording(recording_id)
            except Exception as e:
                print(f"⚠️ CSV update error: {e}")
            
            print(f"💾 Recording #{recording_id} saved to database: '{full_transcript[:50]}...'")
        except Exception as e:
            print(f"⚠️ Error saving recording to database: {e}")
            import traceback
            traceback.print_exc()
    
    # Always emit final_analysis event with current state (even if no final chunk was processed)
    full_transcript = " ".join(session_data.get('transcript', []))
    
    # Create result dictionaries for emit
    sentiment_result_dict = {
        'sentiment': final_sentiment or 'NEUTRAL',
        'confidence': final_sentiment_score or 0.5
    }
    intent_result_dict = {
        'intent': final_intent or 'UNKNOWN',
        'confidence': final_intent_score or 0.5
    }
    emotion_result_dict = {
        'emotion': final_emotion or 'NEUTRAL',
        'confidence': final_emotion_score or 0.5
    }
    
    socketio.emit('final_analysis', {
        'transcript': session_data['transcript'][-1] if session_data.get('transcript') else "",
        'full_transcript': full_transcript,
        'sentiment': sentiment_result_dict,
        'intent': intent_result_dict,
        'emotion': emotion_result_dict,
        'emotion_confidence': emotion_result_dict.get('confidence', 0.5),
        'history': {
            'sentiment': session_data.get('sentiment_history', []),
            'intent': session_data.get('intent_history', []),
            'emotion': session_data.get('emotion_history', []),
            'timestamps': session_data.get('timestamp_history', [])
        }
    })
    print(f"✅ Final analysis emitted with full transcript and history")
    
    socketio.emit('status', {'message': 'Recording stopped - saved to database', 'status': 'stopped'})
    
    # Fetch and emit all recordings for UI update
    try:
        recordings = get_all_recordings()
        socketio.emit('recordings_updated', {'recordings': recordings})
        print(f"📊 Emitted {len(recordings)} recordings to client for display")
    except Exception as e:
        print(f"⚠️ Error fetching recordings: {e}")
        import traceback
        traceback.print_exc()
    
    print("✅ Recording stopped, ready for next session")

@socketio.on('audio_data')
def handle_audio_data(data):
    """Handle incoming audio data - process with Whisper for real-time transcription"""
    global session_data, audio_chunks
    
    if not session_data.get('is_recording', False):
        return
    
    try:
        # Decode base64 audio data
        audio_bytes = base64.b64decode(data.get('audio', ''))
        
        if len(audio_bytes) == 0:
            return
        
        # Store audio chunk
        with audio_lock:
            audio_chunks.append(audio_bytes)
            chunk_count = len(audio_chunks)
            
            # Process every 25 chunks (~6-7 seconds of audio)
            # Larger chunks give Whisper better context for accurate transcription
            # Use larger chunks to avoid fragmenting sentences and improve accuracy
            if chunk_count >= 25:
                # Take last 25 chunks for processing (don't overlap with previous processing)
                chunks_to_process = audio_chunks[-25:]
                combined_audio = b''.join(chunks_to_process)
                
                # Keep last 8 chunks for continuity (avoid reprocessing, but maintain more context)
                audio_chunks = audio_chunks[-8:]
                
                # Process in background thread to avoid blocking
                def process_audio():
                    try:
                        transcriber = get_whisper_transcriber()
                        print(f"🎙️ Processing {len(combined_audio)} bytes of audio...")
                        
                        text = transcriber.transcribe_audio_bytes(combined_audio, sample_rate=16000)
                        
                        # Process any text that Whisper returns (it's usually accurate)
                        if text and text.strip():
                            # Check if this text is significantly different from the last transcript
                            # to avoid duplicate/overlapping transcriptions
                            transcript_list = session_data.get('transcript', [])
                            last_transcript = transcript_list[-1] if transcript_list else ""
                            
                            # Only add if it's new/different text (avoid duplicates from overlapping chunks)
                            text_stripped = text.strip().lower()
                            last_transcript_lower = last_transcript.lower() if last_transcript else ""
                            
                            # Check if the new text is mostly contained in the last transcript
                            # If >75% of words overlap, skip it (likely duplicate) - increased threshold for better accuracy
                            if last_transcript_lower:
                                last_words = set(re.findall(r'\b\w+\b', last_transcript_lower))
                                new_words = set(re.findall(r'\b\w+\b', text_stripped))
                                if last_words and new_words:
                                    overlap = len(last_words & new_words) / max(len(last_words), len(new_words))
                                    if overlap > 0.75:  # More than 75% overlap = likely duplicate (increased from 0.7)
                                        print(f"⏭️ Skipping duplicate transcription: '{text[:50]}...'")
                                        return
                            
                            # Check if text starts with last transcript (common overlap pattern)
                            # Check last 50 characters for better overlap detection
                            if last_transcript_lower:
                                # Check last 50 chars first (for longer overlaps)
                                if len(last_transcript_lower) > 50:
                                    if text_stripped.startswith(last_transcript_lower[-50:]):
                                        overlap_len = len(last_transcript_lower[-50:])
                                        if len(text_stripped) > overlap_len:
                                            text = text[overlap_len:].strip()
                                            if not text:
                                                return
                                # Then check last 40 chars
                                elif len(last_transcript_lower) > 40:
                                    if text_stripped.startswith(last_transcript_lower[-40:]):
                                        overlap_len = len(last_transcript_lower[-40:])
                                        if len(text_stripped) > overlap_len:
                                            text = text[overlap_len:].strip()
                                            if not text:
                                                return
                                # Finally check last 30 chars
                                elif text_stripped.startswith(last_transcript_lower[-30:]):
                                    overlap_len = len(last_transcript_lower[-30:])
                                    if len(text_stripped) > overlap_len:
                                        text = text[overlap_len:].strip()
                                        if not text:
                                            return
                            
                            # Thread-safe transcript update
                            with threading.Lock():
                                session_data['transcript'].append(text)
                            
                            print(f"📝 Transcribed: '{text}'")
                            # Perform analysis (text-based) - only if we added new text
                            sentiment_result = get_sentiment_analyzer().analyze(text)
                            intent_result = get_intent_detector().detect(text)
                            
                            # Perform emotion analysis (audio-based) - runs in same thread but doesn't block socket
                            # Use the same audio chunk for emotion detection
                            try:
                                # Pass transcript text for hybrid emotion detection
                                emotion_result = get_emotion_detector().analyze_emotion_from_bytes(
                                    combined_audio, 
                                    sample_rate=16000,
                                    transcript_text=text
                                )
                            except Exception as e:
                                print(f"⚠️ Error in emotion analysis: {e}")
                                emotion_result = {"emotion": "NEUTRAL", "confidence": 0.5}
                            
                            # Update history
                            timestamp = time.time()
                            
                            # Calculate time since recording start (for heatmap)
                            recording_start = session_data.get('recording_start_time', timestamp)
                            time_since_start = timestamp - recording_start
                            
                            sentiment_entry = {
                                'sentiment': sentiment_result.get('sentiment', 'NEUTRAL'),
                                'score': sentiment_result.get('confidence', 0.5),
                                'timestamp': timestamp
                            }
                            intent_entry = {
                                'intent': intent_result.get('intent', 'UNKNOWN'),
                                'score': intent_result.get('confidence', 0.5),
                                'timestamp': timestamp
                            }
                            emotion_entry = {
                                'emotion': emotion_result.get('emotion', 'NEUTRAL'),
                                'score': emotion_result.get('confidence', 0.5),
                                'timestamp': timestamp,
                                'time_since_start': time_since_start  # For heatmap
                            }
                            
                            session_data['sentiment_history'].append(sentiment_entry)
                            session_data['intent_history'].append(intent_entry)
                            if 'emotion_history' not in session_data:
                                session_data['emotion_history'] = []
                            session_data['emotion_history'].append(emotion_entry)
                            session_data['timestamp_history'].append(timestamp)
                            
                            # Store analysis in database
                            recording_id = session_data.get('current_recording_id')
                            if recording_id:
                                try:
                                    add_analysis_entry(
                                        recording_id,
                                        text,
                                        sentiment_entry['sentiment'],
                                        sentiment_entry['score'],
                                        intent_entry['intent'],
                                        intent_entry['score'],
                                        emotion_entry['emotion'],
                                        emotion_entry['score'],
                                        timestamp
                                    )
                                    
                                    # Update history CSV in real-time
                                    try:
                                        update_history_csv(recording_id)
                                    except Exception as e:
                                        print(f"⚠️ History CSV update error: {e}")
                                    
                                    # Update recording with latest full transcript
                                    full_text = " ".join(session_data['transcript'])
                                    update_recording(
                                        recording_id,
                                        transcript=text,
                                        full_transcript=full_text,
                                        sentiment=sentiment_entry['sentiment'],
                                        sentiment_score=sentiment_entry['score'],
                                        intent=intent_entry['intent'],
                                        intent_score=intent_entry['score'],
                                        emotion=emotion_entry['emotion'],
                                        emotion_score=emotion_entry['score']
                                    )
                                    
                                    # Update CSV in real-time
                                    try:
                                        update_csv_for_recording(recording_id)
                                    except Exception as e:
                                        print(f"⚠️ CSV update error: {e}")
                                    
                                    # Emit updated recording in real-time
                                    # Emit every time to show real-time updates
                                    try:
                                        recordings = get_all_recordings()
                                        socketio.emit('recordings_updated', {'recordings': recordings})
                                    except Exception as e:
                                        print(f"⚠️ Error emitting updated recording: {e}")
                                except Exception as e:
                                    print(f"⚠️ Error storing in database: {e}")
                            
                            # Get full transcript
                            full_text = " ".join(session_data['transcript'])
                            
                            # Emit real-time results
                            result_data = {
                                'text': text,
                                'full_transcript': full_text,
                                'sentiment': sentiment_result,
                                'intent': intent_result,
                                'emotion': emotion_result,
                                'emotion_confidence': emotion_result.get('confidence', 0.5),
                                'timestamp': timestamp,
                                'time_since_start': time_since_start,  # For heatmap visualization
                                'recording_id': recording_id,
                                'history': {
                                    'sentiment': session_data['sentiment_history'][-10:],
                                    'intent': session_data['intent_history'][-10:],
                                    'emotion': session_data.get('emotion_history', [])[-10:],
                                    'timestamps': session_data['timestamp_history'][-10:]
                                }
                            }
                            
                            # Emit to all connected clients
                            socketio.emit('transcript_update', result_data)
                            
                            # Also emit separate emotion event for heatmap
                            emotion_name = emotion_result.get('emotion', 'NEUTRAL')
                            socketio.emit('emotion_update', {
                                'emotion': emotion_name,  # Keep uppercase as returned by model
                                'emotion_confidence': emotion_result.get('confidence', 0.5),
                                'timestamp': time_since_start,
                                'time_since_start': time_since_start,
                                'recording_id': recording_id
                            })
                            
                            print(f"✅ Emitted: '{text[:50]}...' | Sentiment: {sentiment_result.get('sentiment')} | Intent: {intent_result.get('intent')} | Emotion: {emotion_result.get('emotion')} | Time: {time_since_start:.1f}s")
                        else:
                            print(f"⚠️ No speech detected in {len(combined_audio)} bytes")
                    except Exception as e:
                        print(f"❌ Audio processing error: {e}")
                        import traceback
                        traceback.print_exc()
                
                # Start processing thread
                thread = threading.Thread(target=process_audio, daemon=True)
                thread.start()
    
    except Exception as e:
        print(f"❌ Error in handle_audio_data: {e}")
        import traceback
        traceback.print_exc()
        emit('error', {'message': str(e)})

@socketio.on('upload_audio')
def handle_audio_upload(data):
    """Handle uploaded audio file"""
    try:
        audio_bytes = base64.b64decode(data['audio'])
        
        # Transcribe using Whisper
        transcriber = get_whisper_transcriber()
        transcript = transcriber.transcribe_audio_bytes(audio_bytes)
        
        if transcript.strip():
            # Perform analysis
            sentiment_result = get_sentiment_analyzer().analyze(transcript)
            intent_result = get_intent_detector().detect(transcript)
            
            emit('analysis_complete', {
                'transcript': transcript,
                'sentiment': sentiment_result,
                'intent': intent_result
            })
        else:
            emit('error', {'message': 'No speech detected in audio'})
    
    except Exception as e:
        print(f"Error processing uploaded audio: {e}")
        emit('error', {'message': str(e)})

if __name__ == '__main__':
    import sys
    
    # Use port 5001 if 5000 is unavailable (macOS ControlCenter uses 5000)
    port = 5001
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            pass
    
    print("\n" + "="*60)
    print("ML-Powered VoiceInsight Pro Real-time Audio Analysis Server")
    print("="*60)
    print("ML Models Used:")
    print("  • Whisper (OpenAI) - Speech-to-Text")
    print("  • Transformers/RoBERTa - Sentiment Analysis")
    print("  • BART (Facebook) - Intent Detection")
    print("="*60)
    print(f"Access the UI at: http://localhost:{port}")
    print("Press Ctrl+C to stop the server")
    print("="*60 + "\n")
    
    socketio.run(app, host='0.0.0.0', port=port, debug=True, allow_unsafe_werkzeug=True)
