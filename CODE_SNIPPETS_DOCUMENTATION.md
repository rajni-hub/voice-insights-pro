# Business Voice Notes - Code Snippets Documentation

This document contains important code snippets from the project organized by functionality. These snippets are useful for understanding the architecture, implementation details, and key features.

---

## Table of Contents

1. [WebSocket Real-time Communication](#websocket-real-time-communication)
2. [Database Operations](#database-operations)
3. [ML Model Integration](#ml-model-integration)
4. [Real-time Audio Processing](#real-time-audio-processing)
5. [Text Deduplication Logic](#text-deduplication-logic)
6. [CSV Management](#csv-management)
7. [Frontend Charts & Visualization](#frontend-charts--visualization)
8. [API Endpoints](#api-endpoints)

---

## 1. WebSocket Real-time Communication

### Starting a Recording Session

```python
# web_app.py - Lines 166-197

@socketio.on('start_recording')
def handle_start_recording():
    """Handle start recording event - creates a NEW recording session"""
    from datetime import datetime
    global session_data, audio_chunks
    
    # Get start time when recording begins
    start_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    # Create a new recording in database with start_time
    recording_id = create_recording(start_time=start_time)
    
    # Reset session for NEW recording
    session_data['is_recording'] = True
    session_data['transcript'] = []
    session_data['sentiment_history'] = []
    session_data['intent_history'] = []
    session_data['emotion_history'] = []
    session_data['timestamp_history'] = []
    session_data['current_recording_id'] = recording_id
    session_data['recording_start_time'] = time.time()
    
    with audio_lock:
        audio_chunks = []
    
    emit('status', {
        'message': 'New recording started - ML models ready',
        'status': 'recording',
        'recording_id': recording_id
    })
```

### Real-time Audio Data Processing

```python
# web_app.py - Lines 456-700

@socketio.on('audio_data')
def handle_audio_data(data):
    """Handle incoming audio data - process with Whisper for real-time transcription"""
    global session_data, audio_chunks
    
    if not session_data.get('is_recording', False):
        return
    
    try:
        # Decode base64 audio data
        audio_bytes = base64.b64decode(data.get('audio', ''))
        
        # Store audio chunk
        with audio_lock:
            audio_chunks.append(audio_bytes)
            chunk_count = len(audio_chunks)
            
            # Process every 25 chunks (~6-7 seconds of audio)
            if chunk_count >= 25:
                chunks_to_process = audio_chunks[-25:]
                combined_audio = b''.join(chunks_to_process)
                
                # Keep last 8 chunks for continuity
                audio_chunks = audio_chunks[-8:]
                
                # Process in background thread
                def process_audio():
                    transcriber = get_whisper_transcriber()
                    text = transcriber.transcribe_audio_bytes(combined_audio, sample_rate=16000)
                    
                    if text and text.strip():
                        # Check for duplicates/overlaps
                        # ... deduplication logic ...
                        
                        # Perform analysis
                        sentiment_result = get_sentiment_analyzer().analyze(text)
                        intent_result = get_intent_detector().detect(text)
                        emotion_result = get_emotion_detector().analyze_emotion_from_bytes(
                            combined_audio, 
                            sample_rate=16000,
                            transcript_text=text
                        )
                        
                        # Store in database and emit updates
                        socketio.emit('transcript_update', {
                            'text': text,
                            'full_transcript': full_text,
                            'sentiment': sentiment_result,
                            'intent': intent_result,
                            'emotion': emotion_result
                        })
                
                thread = threading.Thread(target=process_audio, daemon=True)
                thread.start()
```

### Emitting Real-time Updates

```python
# web_app.py - Lines 652-684

# Emit real-time results
result_data = {
    'text': text,
    'full_transcript': full_text,
    'sentiment': sentiment_result,
    'intent': intent_result,
    'emotion': emotion_result,
    'emotion_confidence': emotion_result.get('confidence', 0.5),
    'timestamp': timestamp,
    'time_since_start': time_since_start,
    'recording_id': recording_id,
    'history': {
        'sentiment': session_data['sentiment_history'][-10:],
        'intent': session_data['intent_history'][-10:],
        'emotion': session_data.get('emotion_history', [])[-10:],
        'timestamps': session_data['timestamp_history'][-10:]
    }
}

socketio.emit('transcript_update', result_data)
```

---

## 2. Database Operations

### Database Schema Initialization

```python
# database.py - Lines 11-84

def init_db():
    """Initialize the database with required tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recordings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transcript TEXT NOT NULL,
            full_transcript TEXT,
            sentiment TEXT,
            sentiment_score REAL,
            intent TEXT,
            intent_score REAL,
            emotion TEXT,
            emotion_score REAL,
            start_time TIMESTAMP,
            end_time TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS analysis_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recording_id INTEGER,
            text_segment TEXT,
            sentiment TEXT,
            sentiment_score REAL,
            intent TEXT,
            intent_score REAL,
            emotion TEXT,
            emotion_score REAL,
            timestamp REAL,
            FOREIGN KEY (recording_id) REFERENCES recordings(id)
        )
    """)
    
    conn.commit()
    conn.close()
```

### Creating and Updating Recordings

```python
# database.py - Lines 86-163

def create_recording(start_time=None) -> int:
    """Create a new recording session and return its ID"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    if start_time is None:
        start_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    cursor.execute(
        "INSERT INTO recordings (transcript, full_transcript, start_time) VALUES (?, ?, ?)",
        ("", "", start_time)
    )
    recording_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return recording_id

def update_recording(recording_id: int, transcript: str = None, full_transcript: str = None,
                    sentiment: str = None, sentiment_score: float = None,
                    intent: str = None, intent_score: float = None,
                    emotion: str = None, emotion_score: float = None,
                    end_time: str = None):
    """Update a recording with transcript and analysis"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    update_fields = []
    values = []
    
    # Dynamically build update query based on provided fields
    if transcript is not None:
        update_fields.append("transcript = ?")
        values.append(transcript)
    
    # ... similar for other fields ...
    
    if update_fields:
        update_fields.append("updated_at = ?")
        values.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        values.append(recording_id)
        query = f"UPDATE recordings SET {', '.join(update_fields)} WHERE id = ?"
        cursor.execute(query, values)
        conn.commit()
    
    conn.close()
```

### Adding Analysis History

```python
# database.py - Lines 165-177

def add_analysis_entry(recording_id: int, text_segment: str, sentiment: str,
                      sentiment_score: float, intent: str, intent_score: float, 
                      emotion: str = None, emotion_score: float = None, timestamp: float = None):
    """Add an analysis history entry"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO analysis_history 
        (recording_id, text_segment, sentiment, sentiment_score, intent, intent_score, emotion, emotion_score, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (recording_id, text_segment, sentiment, sentiment_score, intent, intent_score, emotion, emotion_score, timestamp))
    conn.commit()
    conn.close()
```

---

## 3. ML Model Integration

### Whisper Speech-to-Text Transcription

```python
# ml_services/whisper_transcriber.py - Lines 32-155

def transcribe_audio_bytes(self, audio_bytes, sample_rate=16000):
    """Transcribe audio bytes to text"""
    try:
        # Need sufficient audio data (at least 3 seconds)
        min_bytes = 48000 * 2  # 3 seconds minimum
        if len(audio_bytes) < min_bytes:
            return ""
        
        model = self.load_model()
        
        # Convert bytes to numpy array (16-bit PCM)
        audio_array = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
        
        # Normalize to [-1, 1] range
        audio_array = audio_array / 32768.0
        
        # Transcribe using Whisper with optimized settings
        result = model.transcribe(
            audio_array,
            fp16=False,
            language="en",
            task="transcribe",
            verbose=False,
            condition_on_previous_text=False,  # Prevents repeated segments
            initial_prompt=None,  # Remove bias
            temperature=0.2,  # Small randomness
            no_speech_threshold=0.5,
            logprob_threshold=-1.2,
            compression_ratio_threshold=2.4
        )
        
        text = result.get("text", "").strip()
        
        # Post-processing: Remove duplicated phrases
        # ... deduplication logic ...
        
        return text
    except Exception as e:
        print(f"❌ Whisper error: {e}")
        return ""
```

### Sentiment Analysis

```python
# ml_services/sentiment_analyzer.py - Lines 33-91

def analyze(self, text: str) -> dict:
    """Analyze sentiment of input text"""
    if not text or not text.strip():
        return {
            "sentiment": "NEUTRAL",
            "score": 0.5,
            "confidence": 0.0
        }
    
    try:
        results = self.sentiment_pipeline(text[:512])  # Limit to 512 tokens
        
        if isinstance(results, list) and len(results) > 0:
            result = results[0]
            
            if isinstance(result, list):
                result = max(result, key=lambda x: x['score'])
            
            label = result['label'].upper()
            score = result['score']
            
            # Normalize labels
            if 'POSITIVE' in label or 'POS' in label:
                normalized_label = "POSITIVE"
            elif 'NEGATIVE' in label or 'NEG' in label:
                normalized_label = "NEGATIVE"
            else:
                normalized_label = "NEUTRAL"
            
            return {
                "sentiment": normalized_label,
                "score": score,
                "confidence": score
            }
    except Exception as e:
        print(f"Error in sentiment analysis: {e}")
        return {"sentiment": "NEUTRAL", "score": 0.5, "confidence": 0.0}
```

### Intent Detection

```python
# ml_services/intent_detector.py - Lines 50-97

def detect(self, text: str, custom_categories: list = None) -> dict:
    """Detect intent from input text"""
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
            # Get top 5 intents
            top_intents = {}
            for label, score in zip(result['labels'][:5], result['scores'][:5]):
                top_intents[label] = round(score, 3)
            
            primary_intent = result['labels'][0]
            confidence = result['scores'][0]
            
            return {
                "intent": primary_intent.upper().replace(" ", "_"),
                "confidence": round(confidence, 3),
                "all_intents": top_intents
            }
    except Exception as e:
        print(f"Error in intent detection: {e}")
        return self._keyword_based_detection(text)  # Fallback
```

### Emotion Detection (Hybrid Audio + Text)

```python
# ml_services/emotion_detector.py - Lines 120-340

def analyze_emotion_from_bytes(self, audio_bytes, sample_rate=16000, transcript_text=None):
    """Analyze emotion from audio bytes with enhanced text validation"""
    try:
        # Need sufficient audio data (at least 2 seconds)
        if len(audio_bytes) < 32000:
            if transcript_text:
                text_emotion = self.analyze_text_emotion(transcript_text)
                if text_emotion:
                    return text_emotion
            return {"emotion": "NEUTRAL", "confidence": 0.5}
        
        model = self.load_model()
        
        # Convert bytes to numpy array
        audio_array = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
        audio_array = audio_array / 32768.0
        
        # Extract features
        inputs = self.extractor(
            audio_array,
            sampling_rate=sample_rate,
            return_tensors="pt"
        )
        inputs = {k: v.to(self.device) for k, v in inputs.items()}
        
        # Run inference
        with torch.no_grad():
            outputs = self.model(**inputs)
            logits = outputs.logits
        
        probs = torch.softmax(logits / 1.2, dim=-1)  # Temperature scaling
        label_id = torch.argmax(probs, dim=-1).item()
        confidence = probs[0][label_id].item()
        
        audio_emotion = self.emotion_map.get(self.labels[label_id].lower(), "NEUTRAL")
        
        # HYBRID VALIDATION: Combine audio + text analysis
        if transcript_text:
            text_emotion = self.analyze_text_emotion(transcript_text)
            
            if text_emotion:
                # Decision logic for hybrid emotion detection
                if audio_confidence < 0.4:
                    # Low audio confidence, trust text
                    return text_emotion
                elif audio_emotion == text_emotion['emotion']:
                    # Emotions match, boost confidence
                    return {
                        'emotion': audio_emotion,
                        'confidence': min(confidence + 0.2, 0.95)
                    }
                # ... more hybrid logic ...
        
        return {"emotion": audio_emotion, "confidence": round(confidence, 3)}
    except Exception as e:
        print(f"❌ Error in emotion detection: {e}")
        return {"emotion": "NEUTRAL", "confidence": 0.5}
```

---

## 4. Real-time Audio Processing

### Audio Chunk Processing Logic

```python
# web_app.py - Lines 476-544

# Process every 25 chunks (~6-7 seconds of audio)
if chunk_count >= 25:
    chunks_to_process = audio_chunks[-25:]
    combined_audio = b''.join(chunks_to_process)
    
    # Keep last 8 chunks for continuity
    audio_chunks = audio_chunks[-8:]
    
    # Deduplication logic
    text_stripped = text.strip().lower()
    last_transcript_lower = last_transcript.lower() if last_transcript else ""
    
    # Check for word overlap (75% threshold)
    if last_transcript_lower:
        last_words = set(re.findall(r'\b\w+\b', last_transcript_lower))
        new_words = set(re.findall(r'\b\w+\b', text_stripped))
        if last_words and new_words:
            overlap = len(last_words & new_words) / max(len(last_words), len(new_words))
            if overlap > 0.75:
                print(f"⏭️ Skipping duplicate transcription")
                return
    
    # Extract new text if overlapping
    if len(last_transcript_lower) > 50:
        if text_stripped.startswith(last_transcript_lower[-50:]):
            overlap_len = len(last_transcript_lower[-50:])
            if len(text_stripped) > overlap_len:
                text = text[overlap_len:].strip()
```

### Frontend Audio Capture

```javascript
// static/js/app.js - Lines 190-247

async function startRecording() {
    try {
        stream = await navigator.mediaDevices.getUserMedia({
            audio: {
                sampleRate: 16000,
                channelCount: 1,
                echoCancellation: true,
                noiseSuppression: true,
            },
        });
        
        audioContext = new (window.AudioContext || window.webkitAudioContext)({
            sampleRate: 16000,
        });

        const source = audioContext.createMediaStreamSource(stream);
        const processor = audioContext.createScriptProcessor(4096, 1, 1);

        processor.onaudioprocess = (e) => {
            if (!isRecording) return;

            const inputData = e.inputBuffer.getChannelData(0);
            const int16Data = new Int16Array(inputData.length);

            // Convert to 16-bit PCM
            for (let i = 0; i < inputData.length; i++) {
                int16Data[i] = Math.max(-32768, Math.min(32767, inputData[i] * 32768));
            }

            // Convert to base64
            const buffer = new ArrayBuffer(int16Data.length * 2);
            const view = new DataView(buffer);
            for (let i = 0; i < int16Data.length; i++) {
                view.setInt16(i * 2, int16Data[i], true); // little-endian
            }
            const base64Audio = btoa(
                String.fromCharCode.apply(null, new Uint8Array(buffer))
            );
            
            socket.emit("audio_data", { audio: base64Audio });
        };

        source.connect(processor);
        processor.connect(audioContext.destination);
        
        isRecording = true;
        socket.emit("start_recording");
    } catch (error) {
        console.error("Error starting recording:", error);
    }
}
```

---

## 5. Text Deduplication Logic

### Phrase-Level Deduplication

```python
# ml_services/whisper_transcriber.py - Lines 110-140

# Post-processing: Remove duplicated phrases FIRST
words = text.split()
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
                    words = words[:pos] + words[pos+phrase_len:]
                    found_dup = True
                    break
            else:
                seen_phrases[phrase] = pos
        
        if found_dup:
            break
    
    text = ' '.join(words)

# Post-processing: Remove duplicated consecutive words
text = re.sub(r'\b(\w+)\s+\1\b', r'\1', text, flags=re.IGNORECASE)
```

### Comprehensive Text Cleaning

```python
# csv_updater.py - Lines 110-325

def remove_repeated_phrases(text):
    """Remove repeated phrases and sentences from text"""
    if not text:
        return text
    
    # Word-level repetitions
    words = text.split()
    if len(words) > 2:
        cleaned_words = []
        for i, word in enumerate(words):
            word_clean = word.lower().strip('.,!?;:')
            if i == 0:
                cleaned_words.append(word)
            else:
                prev_word_clean = cleaned_words[-1].lower().strip('.,!?;:')
                if word_clean == prev_word_clean:
                    continue
                # Check recent words (last 5 words)
                recent_words = [w.lower().strip('.,!?;:') for w in cleaned_words[-5:]]
                if word_clean in recent_words and len(word_clean) > 2:
                    continue
                cleaned_words.append(word)
        text = ' '.join(cleaned_words)
    
    # Remove nonsensical patterns
    nonsensical_patterns = [
        r'\bFind on the\b.*?\bobjectives\b',
        r'\bexpect it\b.*?\boutcomes\b',
        r'\bthe the\b',
        r'\band and\b',
        # ... more patterns ...
    ]
    
    for pattern in nonsensical_patterns:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    # Sentence-level deduplication
    sentences = re.split(r'[.!?]\s+', text)
    seen = []
    result_sentences = []
    
    for sentence in sentences:
        normalized = re.sub(r'\s+', ' ', sentence.lower().strip())
        
        # Check for duplicates
        is_duplicate = False
        for seen_sentence in seen:
            if normalized == seen_sentence:
                is_duplicate = True
                break
            
            # Check word overlap
            seen_words = set(re.findall(r'\b\w+\b', seen_sentence))
            current_words = set(re.findall(r'\b\w+\b', normalized))
            if seen_words and current_words:
                overlap = len(seen_words & current_words) / max(len(seen_words), len(current_words))
                if overlap > 0.65:
                    is_duplicate = True
                    break
        
        if not is_duplicate:
            seen.append(normalized)
            result_sentences.append(sentence)
    
    return ' '.join(result_sentences)
```

---

## 6. CSV Management

### Combining Consecutive Segments

```python
# csv_updater.py - Lines 327-422

def combine_consecutive_segments(entries):
    """Combine consecutive transcript segments from the same recording into complete sentences"""
    if not entries:
        return []
    
    combined = []
    current_group = None
    
    for entry in entries:
        recording_id = entry['recording_id']
        text_segment = (entry['text_segment'] or '').strip()
        
        if not text_segment:
            continue
        
        # If new recording_id, save previous group and start new one
        if current_group is None or current_group['recording_id'] != recording_id:
            if current_group is not None:
                current_group['text_segment'] = remove_repeated_phrases(current_group['text_segment'])
                combined.append(current_group)
            
            current_group = {
                'recording_id': recording_id,
                'timestamp': entry['timestamp'],
                'text_segment': text_segment,
                'sentiment': entry['sentiment'] or '',
                'sentiment_score': float(entry['sentiment_score'] or 0),
                # ... other fields ...
            }
        else:
            # Same recording_id - combine text segments intelligently
            current_text = current_group['text_segment'].strip()
            new_text = text_segment.strip()
            
            # Check for duplicates or overlapping content
            if new_lower in current_lower:
                continue  # Skip if already contained
            elif current_lower in new_lower:
                current_group['text_segment'] = new_text  # Replace
            else:
                # Check for edge overlap
                overlap = False
                for i in range(min(len(current_text), len(new_text)), 0, -1):
                    if current_text[-i:].lower() == new_text[:i].lower():
                        current_group['text_segment'] = current_text + new_text[i:]
                        overlap = True
                        break
                
                if not overlap:
                    current_group['text_segment'] = current_text + ' ' + new_text
            
            # Use highest confidence scores
            if float(entry['sentiment_score'] or 0) > current_group['sentiment_score']:
                current_group['sentiment'] = entry['sentiment'] or ''
                current_group['sentiment_score'] = float(entry['sentiment_score'] or 0)
    
    return combined
```

### CSV Export Functions

```python
# csv_updater.py - Lines 38-108

def update_recordings_csv(recording_id=None):
    """Update recordings CSV with latest data from database"""
    try:
        ensure_csv_headers()
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if recording_id:
            cursor.execute("SELECT * FROM recordings WHERE id = ?", (recording_id,))
            recordings = cursor.fetchall()
        else:
            cursor.execute("SELECT * FROM recordings ORDER BY created_at DESC")
            recordings = cursor.fetchall()
        
        fieldnames = [
            'id', 'start_time', 'end_time', 'full_transcript',
            'sentiment', 'sentiment_score', 'intent', 'intent_score',
            'emotion', 'emotion_score'
        ]
        
        with open(RECORDINGS_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for rec in recordings:
                start_time = rec['start_time'] if 'start_time' in rec.keys() and rec['start_time'] else rec['created_at']
                end_time = rec['end_time'] if 'end_time' in rec.keys() and rec['end_time'] else rec['updated_at']
                
                # Clean up full_transcript with deduplication
                full_transcript = rec['full_transcript'] or rec['transcript'] or ''
                if full_transcript:
                    full_transcript = remove_repeated_phrases(full_transcript)
                
                writer.writerow({
                    'id': rec['id'],
                    'start_time': start_time,
                    'end_time': end_time,
                    'full_transcript': full_transcript,
                    'sentiment': rec['sentiment'] or '',
                    'sentiment_score': rec['sentiment_score'] or 0.0,
                    # ... other fields ...
                })
        
        conn.close()
        print(f"✅ Updated {RECORDINGS_CSV} ({len(recordings)} recordings)")
    except Exception as e:
        print(f"❌ Error updating recordings CSV: {e}")
```

---

## 7. Frontend Charts & Visualization

### Chart Initialization

```javascript
// static/js/app.js - Lines 700-867

function initializeCharts() {
    // Sentiment Over Time Chart
    const sentimentCtx = document.getElementById("sentimentChart");
    if (sentimentCtx) {
        sentimentChart = new Chart(sentimentCtx, {
            type: "line",
            data: {
                labels: [],
                datasets: [
                    {
                        label: "Positive",
                        data: [],
                        borderColor: "#059669",
                        backgroundColor: "rgba(5, 150, 105, 0.1)",
                        tension: 0.4,
                    },
                    {
                        label: "Negative",
                        data: [],
                        borderColor: "#dc2626",
                        backgroundColor: "rgba(220, 38, 38, 0.1)",
                        tension: 0.4,
                    },
                    {
                        label: "Neutral",
                        data: [],
                        borderColor: "#6c757d",
                        backgroundColor: "rgba(108, 117, 125, 0.1)",
                        tension: 0.4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: true, position: "top" },
                },
                scales: {
                    y: { beginAtZero: true, max: 100 },
                },
            },
        });
    }
    
    // Emotion Heatmap
    const heatmapCtx = document.getElementById("emotionHeatmap");
    if (heatmapCtx) {
        emotionHeatmap = new Chart(heatmapCtx, {
            type: "bubble",
            data: {
                datasets: [],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        title: { display: true, text: "Time (seconds)" },
                        beginAtZero: true,
                    },
                    y: {
                        title: { display: true, text: "Emotion" },
                        type: "category",
                        labels: ["HAPPY", "SAD", "ANGRY", "NEUTRAL", "FEAR", "SURPRISE"],
                    },
                },
            },
        });
    }
}
```

### Real-time Chart Updates

```javascript
// static/js/app.js - Lines 870-1037

function updateSentimentChart() {
    if (!sentimentChart) return;
    
    if (sentimentHistory.length === 0) {
        sentimentChart.data.labels = [];
        sentimentChart.data.datasets.forEach(d => d.data = []);
        sentimentChart.update("none");
        return;
    }
    
    const labels = sentimentHistory.map((_, i) => {
        const entryNum = i + 1;
        return entryNum <= 10 ? `#${entryNum}` : entryNum % 5 === 0 ? `#${entryNum}` : "";
    });
    
    const positive = sentimentHistory.map((h) => {
        const sentimentUpper = (h.sentiment || "").toUpperCase();
        return sentimentUpper === "POSITIVE" ? (h.score || h.confidence || 0) * 100 : 0;
    });
    
    const negative = sentimentHistory.map((h) => {
        const sentimentUpper = (h.sentiment || "").toUpperCase();
        return sentimentUpper === "NEGATIVE" ? (h.score || h.confidence || 0) * 100 : 0;
    });
    
    const neutral = sentimentHistory.map((h) => {
        const sentimentUpper = (h.sentiment || "").toUpperCase();
        return sentimentUpper === "NEUTRAL" ? (h.score || h.confidence || 0) * 100 : 0;
    });
    
    sentimentChart.data.labels = labels;
    sentimentChart.data.datasets[0].data = positive;
    sentimentChart.data.datasets[1].data = negative;
    sentimentChart.data.datasets[2].data = neutral;
    sentimentChart.update();
}

function updateEmotionHeatmap(emotionData) {
    if (!emotionHeatmap || !emotionData) return;
    
    const emotionMap = {
        HAPPY: 0,
        SAD: 1,
        ANGRY: 2,
        NEUTRAL: 3,
        FEAR: 4,
        SURPRISE: 5,
    };
    
    const emotion = (emotionData.emotion || "NEUTRAL").toUpperCase();
    const yIndex = emotionMap[emotion] !== undefined ? emotionMap[emotion] : 3;
    const timeSinceStart = emotionData.time_since_start || emotionData.timestamp || 0;
    const confidence = (emotionData.confidence || 0) * 100;
    
    // Find or create dataset for this emotion
    let datasetIndex = emotionHeatmap.data.datasets.findIndex(
        (ds) => ds.label === emotion
    );
    
    if (datasetIndex === -1) {
        const colors = {
            HAPPY: "rgba(5, 150, 105, 0.6)",
            SAD: "rgba(37, 99, 235, 0.6)",
            ANGRY: "rgba(220, 38, 38, 0.6)",
            // ... more colors ...
        };
        
        emotionHeatmap.data.datasets.push({
            label: emotion,
            data: [],
            backgroundColor: colors[emotion] || "rgba(108, 117, 125, 0.6)",
            borderColor: colors[emotion] || "rgba(108, 117, 125, 0.8)",
        });
        datasetIndex = emotionHeatmap.data.datasets.length - 1;
    }
    
    // Add new data point (x: time, y: emotion index, r: confidence)
    emotionHeatmap.data.datasets[datasetIndex].data.push({
        x: timeSinceStart,
        y: yIndex,
        r: Math.max(5, confidence / 2), // Bubble size based on confidence
    });
    
    emotionHeatmap.update("none");
}
```

### Recording History Display

```javascript
// static/js/app.js - Lines 520-669

function displayRecordings(recordings) {
    const recordingsList = document.getElementById("recordingsList");
    if (!recordingsList) return;
    
    if (recordings.length === 0) {
        recordingsList.innerHTML = '<div class="no-recordings">No recordings yet.</div>';
        return;
    }
    
    recordingsList.innerHTML = "";
    
    recordings.forEach((recording) => {
        const recordingDiv = document.createElement("div");
        recordingDiv.className = "recording-item";
        
        // Parse and format timestamp
        let dateStr;
        if (recording.created_at) {
            const timestamp = recording.created_at;
            if (timestamp.includes(" ") && timestamp.match(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/)) {
                const [datePart, timePart] = timestamp.split(" ");
                const [year, month, day] = datePart.split("-").map(Number);
                const monthNames = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
                dateStr = `${monthNames[month - 1]} ${day}, ${year}, ${timePart}`;
            }
        }
        
        const sentimentClass = recording.sentiment ? recording.sentiment.toLowerCase() : "neutral";
        const sentimentScore = recording.sentiment_score ? (recording.sentiment_score * 100).toFixed(1) + "%" : "N/A";
        
        recordingDiv.innerHTML = `
            <div class="recording-header">
                <span class="recording-id">Recording #${recording.id}</span>
                <span class="recording-date">${dateStr}</span>
            </div>
            <div class="recording-transcript">
                ${recording.full_transcript || recording.transcript || "No transcript available"}
            </div>
            <div class="recording-analysis">
                <span class="recording-badge sentiment-badge ${sentimentClass}">
                    Sentiment: ${recording.sentiment} (${sentimentScore})
                </span>
                <span class="recording-badge intent-badge">
                    Intent: ${recording.intent.replace(/_/g, " ")} (${(recording.intent_score * 100).toFixed(1)}%)
                </span>
                <span class="recording-badge emotion-badge">
                    Emotion: ${recording.emotion.replace(/_/g, " ")} (${(recording.emotion_score * 100).toFixed(1)}%)
                </span>
            </div>
        `;
        
        recordingsList.appendChild(recordingDiv);
    });
}
```

---

## 8. API Endpoints

### Text Analysis Endpoint

```python
# web_app.py - Lines 83-114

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
        
        # Perform analysis (lazy load models if needed)
        sentiment_result = get_sentiment_analyzer().analyze(text)
        intent_result = get_intent_detector().detect(text)
        
        return jsonify({
            'sentiment': sentiment_result,
            'intent': intent_result,
            'text': text
        })
    except Exception as e:
        print(f"Error in analyze_text: {e}")
        return jsonify({'error': str(e)}), 500
```

### Recordings Endpoint

```python
# web_app.py - Lines 129-137

@app.route('/api/recordings', methods=['GET'])
def get_recordings():
    """Get all stored recordings"""
    try:
        recordings = get_all_recordings()
        return jsonify({'recordings': recordings})
    except Exception as e:
        print(f"Error getting recordings: {e}")
        return jsonify({'error': str(e)}), 500
```

### Health Check Endpoint

```python
# web_app.py - Lines 116-127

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
```

---

## Key Design Patterns

### Lazy Loading of ML Models

```python
# web_app.py - Lines 29-59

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
```

### Thread-Safe Audio Processing

```python
# web_app.py - Lines 61-63

audio_chunks = []
audio_lock = threading.Lock()

# Usage
with audio_lock:
    audio_chunks.append(audio_bytes)
```

### Session Data Management

```python
# web_app.py - Lines 66-73

session_data = {
    'transcript': [],
    'sentiment_history': [],
    'intent_history': [],
    'emotion_history': [],
    'is_recording': False,
    'timestamp_history': [],
    'current_recording_id': None,
    'recording_start_time': None
}
```

---

## Summary

This project implements a real-time voice analysis system with:

- **Real-time WebSocket communication** for live audio streaming
- **ML model integration** (Whisper, RoBERTa, BART, HuBERT) with lazy loading
- **Hybrid emotion detection** combining audio and text analysis
- **Comprehensive deduplication** to handle Whisper transcription artifacts
- **Database persistence** with SQLite for recordings and analysis history
- **CSV export** with intelligent segment combination
- **Real-time visualization** using Chart.js for sentiment, intent, and emotion tracking

All code follows best practices for error handling, thread safety, and efficient resource management.

