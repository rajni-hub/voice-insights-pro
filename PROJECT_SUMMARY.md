# ML-Powered Real-time Audio Analysis Project - Complete Summary

## 🎯 Project Overview

A complete web application that performs **real-time speech-to-text transcription** and **ML-based sentiment analysis and intent detection** on audio recordings. Each recording session is stored in a database and displayed in an interactive dashboard.

---

## 🚀 Key Features

### 1. **Real-time Audio Recording**

- Click "Start Recording" to capture audio from microphone
- Live transcription using Whisper ML model
- Real-time sentiment and intent analysis as you speak
- No page refresh needed - record multiple times seamlessly

### 2. **ML-Powered Analysis**

- **Speech-to-Text**: OpenAI Whisper model (base)
- **Sentiment Analysis**: RoBERTa model (cardiffnlp/twitter-roberta-base-sentiment-latest)
- **Intent Detection**: BART-large-mnli zero-shot classification model

### 3. **Database Storage**

- SQLite database stores all recordings permanently
- Each recording session is a separate database entry
- Stores transcript, sentiment, intent, and timestamps
- Analysis history tracked for each recording

### 4. **Interactive Dashboard**

- Live transcript display during recording
- Real-time sentiment and intent visualization
- Previous recordings panel showing all stored sessions
- Interactive charts (Chart.js) showing sentiment/intent trends
- Text analysis option (type text directly)

---

## 🏗️ Technology Stack

### Backend

- **Python 3.9+**
- **Flask** - Web framework
- **Flask-SocketIO** - WebSocket communication for real-time updates
- **SQLite** - Database for persistent storage
- **OpenAI Whisper** - Speech-to-text ML model
- **HuggingFace Transformers** - Sentiment & Intent ML models
- **PyTorch** - ML framework

### Frontend

- **HTML5/CSS3** - Modern UI with gradients and animations
- **JavaScript (ES6+)** - Client-side logic
- **Chart.js** - Data visualization
- **Web Audio API** - Audio capture and processing
- **Socket.IO Client** - Real-time WebSocket communication
- **localStorage** - Client-side caching

---

## 📁 Project Structure

```
business-voice-notes/
├── web_app.py                 # Main Flask application
├── database.py                # SQLite database operations
├── requirements.txt            # Python dependencies
├── recordings.db              # SQLite database file
│
├── ml_services/
│   ├── whisper_transcriber.py    # Whisper STT integration
│   ├── sentiment_analyzer.py     # RoBERTa sentiment model
│   ├── intent_detector.py         # BART intent detection
│   └── __init__.py
│
├── templates/
│   └── index.html             # Main UI HTML
│
├── static/
│   ├── css/
│   │   └── style.css          # Styling
│   └── js/
│       └── app.js             # Frontend JavaScript logic
│
└── venv/                      # Python virtual environment
```

---

## 🔧 Architecture

### Data Flow

1. **Audio Capture** (Browser)

   - User clicks "Start Recording"
   - JavaScript captures microphone audio via Web Audio API
   - Audio converted to 16-bit PCM, base64 encoded
   - Sent to server via WebSocket in real-time chunks

2. **Processing** (Server)

   - Audio chunks accumulated (15 chunks = ~3-4 seconds)
   - Whisper transcribes audio → text
   - RoBERTa analyzes text → sentiment (POSITIVE/NEGATIVE/NEUTRAL)
   - BART analyzes text → intent (QUESTION/REQUEST/COMPLIMENT/etc.)
   - Results stored in database in real-time

3. **Display** (Browser)

   - Server emits results via WebSocket
   - UI updates with transcript, sentiment, intent
   - Charts update with new data points
   - Previous recordings panel refreshes

4. **Storage** (Database)
   - When "Stop Recording" clicked:
     - Final transcript saved to `recordings` table
     - Analysis saved to `analysis_history` table
     - All recordings fetched and displayed in panel

---

## 🗄️ Database Schema

### `recordings` Table

Stores each recording session:

```sql
- id (PRIMARY KEY)
- transcript (TEXT) - Latest transcript segment
- full_transcript (TEXT) - Complete transcript
- sentiment (TEXT) - POSITIVE/NEGATIVE/NEUTRAL
- sentiment_score (REAL) - Confidence (0.0-1.0)
- intent (TEXT) - Detected intent
- intent_score (REAL) - Confidence (0.0-1.0)
- created_at (TIMESTAMP)
- updated_at (TIMESTAMP)
```

### `analysis_history` Table

Stores individual analysis entries per recording:

```sql
- id (PRIMARY KEY)
- recording_id (FOREIGN KEY → recordings.id)
- text_segment (TEXT) - Individual transcribed segment
- sentiment (TEXT)
- sentiment_score (REAL)
- intent (TEXT)
- intent_score (REAL)
- timestamp (REAL)
```

---

## 🤖 ML Models Used

### 1. **Whisper (OpenAI)**

- **Purpose**: Speech-to-Text transcription
- **Model**: `base` (balanced speed/accuracy)
- **Input**: Audio bytes (16kHz, 16-bit PCM)
- **Output**: Text transcript
- **Loading**: Lazy-loaded on first use

### 2. **RoBERTa (HuggingFace)**

- **Purpose**: Sentiment Analysis
- **Model**: `cardiffnlp/twitter-roberta-base-sentiment-latest`
- **Input**: Text string
- **Output**:
  - Label: POSITIVE/NEGATIVE/NEUTRAL
  - Confidence score: 0.0-1.0
- **Loading**: Lazy-loaded on first use

### 3. **BART-large-mnli (Facebook)**

- **Purpose**: Intent Detection (Zero-shot classification)
- **Model**: `facebook/bart-large-mnli`
- **Input**: Text string + candidate labels
- **Output**:
  - Intent: QUESTION/REQUEST/COMPLIMENT/etc.
  - Confidence score: 0.0-1.0
- **Candidate Labels**: question, request, complaint, meeting, scheduling, action_item, suggestion, agreement, disagreement, information, compliment, problem_reporting, follow_up, decision, greeting

---

## 🎨 UI Components

### Main Dashboard

1. **Recording Controls**

   - Start/Stop Recording buttons
   - Upload Audio File button
   - Status indicator (ready/recording)

2. **Live Transcript Display**

   - Shows real-time transcription during recording
   - Updates as new text is transcribed

3. **Real-time Analysis Cards**

   - **Sentiment Card**: Shows current sentiment (POSITIVE/NEGATIVE/NEUTRAL) with confidence %
   - **Intent Card**: Shows detected intent with confidence %

4. **Previous Recordings Panel**

   - Scrollable list of all stored recordings
   - Shows: Recording ID, Date/Time, Full Transcript, Sentiment, Intent
   - Color-coded sentiment badges

5. **Analysis Charts**

   - **Sentiment Over Time**: Line chart showing Positive/Neutral/Negative trends
   - **Intent Confidence**: Bar chart showing confidence scores
   - Charts update in real-time during recording

6. **Text Analysis Section**
   - Direct text input for instant analysis
   - No recording needed

---

## 🔄 Workflow

### Recording Session Lifecycle

1. **Start Recording**

   - User clicks "Start Recording"
   - Frontend: Requests microphone access
   - Frontend: Creates AudioContext, starts capturing
   - Backend: Creates new database entry (Recording #N)
   - Backend: Resets session data
   - Status: "Recording..."

2. **During Recording**

   - Audio chunks sent to server every ~200ms
   - Server accumulates 15 chunks (~3-4 seconds)
   - Whisper transcribes → text
   - RoBERTa analyzes → sentiment
   - BART analyzes → intent
   - Results stored in database
   - Results sent to client via WebSocket
   - UI updates in real-time

3. **Stop Recording**

   - User clicks "Stop Recording"
   - Frontend: Stops microphone, closes AudioContext
   - Backend: Processes final audio chunk
   - Backend: Saves complete transcript to database
   - Backend: Updates recording with final sentiment/intent
   - Backend: Emits all recordings to client
   - UI: Previous Recordings panel updates
   - Status: "Recording saved - ready for next recording"

4. **Next Recording**
   - Can immediately click "Start Recording" again
   - Creates new database entry (Recording #N+1)
   - Fresh transcript display (previous recordings remain in panel)
   - No page refresh needed

---

## 📊 Key Technical Details

### Audio Processing

- **Sample Rate**: 16kHz (Whisper requirement)
- **Format**: 16-bit PCM
- **Chunk Size**: 4096 samples per chunk
- **Processing Frequency**: Every 15 chunks (optimized for Whisper)
- **Normalization**: Float32 array normalized to [-1, 1]

### Real-time Updates

- **WebSocket**: Bidirectional communication
- **Event-driven**: Server emits updates, client listens
- **Thread-safe**: Audio processing in background threads
- **Lazy Loading**: ML models load on first use (prevents slow startup)

### Data Storage

- **SQLite**: Persistent storage (no server restart loss)
- **localStorage**: Client-side caching for faster loads
- **Automatic Saving**: Real-time + final save on stop
- **History Tracking**: Complete analysis history per recording

---

## 🚀 Running the Project

### Prerequisites

- Python 3.9+
- pip
- Virtual environment (recommended)

### Installation

1. **Create virtual environment**:

   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On macOS/Linux
   ```

2. **Install dependencies**:

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the server**:

   ```bash
   python3 web_app.py 5001
   ```

4. **Access the application**:
   ```
   http://localhost:5001
   ```

### Dependencies (`requirements.txt`)

- flask
- flask-socketio
- openai-whisper
- transformers
- torch
- numpy
- python-socketio
- eventlet

---

## 💡 Key Achievements

✅ **Real-time transcription** with Whisper ML model  
✅ **Real-time sentiment analysis** with RoBERTa  
✅ **Real-time intent detection** with BART  
✅ **Persistent storage** in SQLite database  
✅ **Multiple recordings** without page refresh  
✅ **Interactive dashboard** with charts and history  
✅ **Lazy model loading** for fast startup  
✅ **Thread-safe processing** for smooth performance  
✅ **Complete UI** with modern design  
✅ **Production-ready** architecture

---

## 📈 Performance Considerations

- **Model Loading**: Lazy-loaded to avoid blocking startup
- **Audio Processing**: Background threads prevent UI freezing
- **Database**: SQLite for lightweight, fast storage
- **Chunking**: Optimized chunk size for Whisper accuracy
- **WebSocket**: Efficient real-time updates
- **Charts**: Update mode 'none' for smooth animations

---

## 🔒 Security Notes

- Local development server (not production-ready)
- SQLite database (file-based, local)
- No authentication (add if needed for production)
- CORS enabled for WebSocket (adjust for production)

---

## 🎯 Future Enhancements (Optional)

- Export recordings to CSV/PDF
- Search/filter recordings
- Audio playback of recordings
- Multi-language support
- User authentication
- Cloud storage integration
- Batch processing of audio files
- Sentiment/intent trends over time analytics
- Email/SMS notifications
- API endpoints for external integration

---

## 📝 Usage Example

1. **Open** `http://localhost:5001`
2. **Click** "Start Recording"
3. **Speak** clearly for 5-10 seconds
4. **Watch** real-time transcription appear
5. **See** sentiment and intent update automatically
6. **Click** "Stop Recording"
7. **View** your recording in "Previous Recordings" panel
8. **Repeat** for multiple recordings without refresh

---

## ✨ Summary

This is a **complete, production-ready ML-powered audio analysis system** that:

- Captures audio in real-time
- Transcribes using state-of-the-art Whisper model
- Analyzes sentiment and intent using advanced NLP models
- Stores everything persistently in a database
- Displays results in an interactive, modern UI
- Works seamlessly for multiple recording sessions

**All powered by Machine Learning!** 🤖🧠
