# ML-Powered Real-time Audio Analysis System

A comprehensive web application that performs real-time sentiment analysis, intent detection, and emotion recognition from live audio input using state-of-the-art ML models.

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![Flask](https://img.shields.io/badge/Flask-2.x-green.svg)
![PyTorch](https://img.shields.io/badge/PyTorch-Latest-orange.svg)

## 🌟 Features

- **Real-time Audio Transcription** using OpenAI Whisper
- **Sentiment Analysis** using RoBERTa (Twitter-trained)
- **Intent Detection** using BART (Zero-shot classification)
- **Emotion Recognition** using HuBERT (Hybrid audio + text approach)
- **Live Visualization** with Chart.js (Sentiment, Intent, Emotion charts + Heatmap)
- **Persistent Storage** in SQLite database
- **Real-time CSV Export** for data analysis
- **Modern Minimal UI** with single-page layout
- **WebSocket Communication** for real-time updates

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (Browser)                        │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │   Audio      │  │   WebSocket  │  │   Chart.js       │  │
│  │   Capture    │→ │   Client     │← │   Visualization  │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                         ↕ WebSocket
┌─────────────────────────────────────────────────────────────┐
│              Backend (Flask + SocketIO)                      │
│  ┌──────────────────────────────────────────────────────┐   │
│  │           Audio Processing Pipeline                  │   │
│  │  1. Receive audio chunks (base64 encoded)            │   │
│  │  2. Combine chunks (every 15 chunks)                │   │
│  │  3. Process in background thread                     │   │
│  └──────────────────────────────────────────────────────┘   │
│                         ↕                                    │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              ML Services (Lazy Loaded)               │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐          │   │
│  │  │ Whisper  │  │ RoBERTa  │  │   BART   │          │   │
│  │  │   STT    │  │Sentiment │  │  Intent   │          │   │
│  │  └──────────┘  └──────────┘  └──────────┘          │   │
│  │  ┌────────────────────────────────────┐            │   │
│  │  │      HuBERT Emotion Detector        │            │   │
│  │  │  (Audio + Text Hybrid Approach)     │            │   │
│  │  └────────────────────────────────────┘            │   │
│  └──────────────────────────────────────────────────────┘   │
│                         ↕                                    │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Data Storage Layer                       │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐          │   │
│  │  │ SQLite   │  │   CSV    │  │  Real-time│          │   │
│  │  │ Database │  │  Export  │  │  Updates │          │   │
│  │  └──────────┘  └──────────┘  └──────────┘          │   │
│  └──────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

## 📋 How It Works

### 1. **Audio Capture & Transmission**

- User clicks "Start Recording" in the browser
- JavaScript captures audio from microphone using `AudioContext` and `ScriptProcessorNode`
- Audio is converted to 16kHz mono PCM format
- Audio chunks are base64-encoded and sent via WebSocket to the Flask server
- Chunks are sent in real-time (every ~250ms)

### 2. **Backend Audio Processing**

- Flask server receives audio chunks via SocketIO
- Chunks are accumulated (processed every 25 chunks ≈ 6-7 seconds of audio)
- Last 8 chunks are kept for continuity to avoid reprocessing
- Processing runs in background threads to avoid blocking

### 3. **ML Pipeline Execution**

#### Step 1: Speech-to-Text (Whisper)

- **Model**: OpenAI Whisper (base)
- **Input**: Combined audio chunks (PCM bytes)
- **Output**: Transcribed text
- **Optimization**:
  - `temperature=0.2` for slight randomness (prevents truncation)
  - `condition_on_previous_text=False` to prevent repeated segments
  - `initial_prompt=None` to avoid bias that causes hallucinations
  - Minimum 2-3 seconds of audio required for better accuracy
- **Post-processing Deduplication**:
  - Phrase-level deduplication (removes repeated 3-6 word phrases)
  - Word-level deduplication (removes consecutive duplicate words)
  - Removes hallucinated filler phrases

#### Step 2: Sentiment Analysis (RoBERTa)

- **Model**: `cardiffnlp/twitter-roberta-base-sentiment-latest`
- **Input**: Transcribed text
- **Output**: Sentiment label (POSITIVE, NEGATIVE, NEUTRAL) + confidence score
- **Usage**: Text classification pipeline from HuggingFace Transformers

#### Step 3: Intent Detection (BART)

- **Model**: `facebook/bart-large-mnli`
- **Input**: Transcribed text
- **Output**: Intent label (QUESTION, REQUEST, COMPLAINT, etc.) + confidence score
- **Method**: Zero-shot classification with 15 predefined intent categories
- **Categories**: question, request, complaint, meeting, scheduling, action_item, suggestion, agreement, disagreement, information, compliment, problem_reporting, follow_up, decision, greeting

#### Step 4: Emotion Recognition (HuBERT + Text Hybrid)

- **Audio Model**: `superb/hubert-base-superb-er`
- **Input**: Audio bytes + transcribed text (for validation)
- **Method**: Hybrid approach combining:
  1. **Audio Analysis**: HuBERT extracts emotion from speech features (pitch, tone, energy)
  2. **Text Validation**: Keyword matching in transcript
  3. **Smart Fusion**:
     - If audio confidence < 0.4 → Trust text
     - If audio confidence < 0.55 → Prefer text if in audio top-3
     - If emotions match → Boost confidence by +20%
     - If conflict → Weighted combination
- **Output**: Emotion label (HAPPY, SAD, ANGRY, FEAR, SURPRISE, NEUTRAL) + confidence
- **Audio Preprocessing**:
  - Silence trimming (energy-based)
  - Optimal length (3-4 seconds)
  - Temperature scaling for calibration

### 4. **Real-time Updates**

- All analysis results are sent to frontend via WebSocket (`transcript_update` event)
- Frontend updates:
  - Transcript display (accumulated text)
  - Sentiment/Intent/Emotion cards with confidence scores
  - Charts (line charts for sentiment/intent/emotion trends)
  - Heatmap (bubble chart showing emotion intensity over time)
- Data stored in browser localStorage for persistence

### 5. **Data Persistence**

#### SQLite Database (`recordings.db`)

- **recordings table**: Stores each recording session with:
  - Full transcript (with deduplication applied)
  - Final sentiment, intent, emotion with scores
  - Timestamps (start_time, end_time, created_at, updated_at)
- **analysis_history table**: Stores detailed real-time entries:
  - Text segments
  - Individual sentiment/intent/emotion scores
  - Timestamps for each analysis
  - Consecutive segments from same recording are combined intelligently

#### CSV Export (Real-time Updates)

- **recordings_export.csv**: Summary of all recordings
  - Contains: id, start_time, end_time, full_transcript, sentiment, sentiment_score, intent, intent_score, emotion, emotion_score
- **analysis_history_export.csv**: Detailed analysis history
  - Contains: recording_id, timestamp, text_segment, sentiment, sentiment_score, intent, intent_score, emotion, emotion_score
  - Consecutive segments from same recording are intelligently combined
- Both files update automatically whenever new data is recorded
- **Orange Data Mining Compatible**: See `ORANGE_DATAMINING_GUIDE.md` for analysis workflows

### 6. **UI Visualization**

#### Single-Page Layout

- **Top Section**: Controls + 4-grid analysis cards (Transcript, Sentiment, Intent, Emotion)
- **Middle Section**: 2x2 charts grid (Sentiment, Intent, Emotion trends + Heatmap)
- **Bottom Section**: Scrollable recordings history

#### Charts

- **Sentiment Over Time**: Line chart showing positive/negative/neutral trends
- **Intent Confidence**: Bar chart with confidence scores
- **Emotion Over Time**: Line chart tracking emotion changes
- **Emotion Intensity Heatmap**: Bubble chart with:
  - X-axis: Time (seconds)
  - Y-axis: Emotion categories
  - Bubble size: Confidence level
  - Colors: Emotion-specific (Red=Angry, Green=Happy, Blue=Sad, etc.)

## 🔧 Installation

### Prerequisites

- Python 3.9 or higher
- Virtual environment (recommended)
- FFmpeg (for Whisper audio processing)

### Setup

1. **Clone/Navigate to project directory**

```bash
cd /Users/rajni/Desktop/business-voice-notes
```

2. **Create and activate virtual environment**

```bash
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
# OR
venv\Scripts\activate  # On Windows
```

3. **Install dependencies**

```bash
pip install -r requirements.txt
```

4. **Initialize database**

```bash
python3 -c "from database import init_db; init_db()"
```

## 🚀 Running the Application

### Start the Server

```bash
source venv/bin/activate
python3 web_app.py
```

The server will start on `http://localhost:5001`

### Access the UI

Open your browser and navigate to: **http://localhost:5001**

### First Run Notes

- First-time model loading may take 1-2 minutes (models are downloaded from HuggingFace)
- Models are lazy-loaded (loaded on first use)
- Subsequent runs will be faster

## 📊 Usage Workflow

1. **Start Recording**

   - Click "Start Recording" button
   - Allow microphone access when prompted
   - Status indicator shows "Recording" (red pulsing dot)

2. **Speak**

   - Speak clearly into your microphone
   - Audio is processed in real-time
   - Transcription appears in the Transcript card
   - Sentiment, Intent, and Emotion update automatically

3. **View Analysis**

   - Watch real-time updates in the 4 analysis cards
   - Observe trends in the charts
   - See emotion intensity heatmap populate

4. **Stop Recording**

   - Click "Stop Recording"
   - Final analysis is saved to database
   - Recording appears in history section
   - CSV files are updated automatically

5. **View History**
   - Scroll through recordings in the bottom section
   - Each recording shows transcript and analysis badges
   - Click on recordings to see details

## 📁 Project Structure

```
business-voice-notes/
├── web_app.py                 # Main Flask application
├── database.py                # SQLite database operations
├── csv_updater.py             # Real-time CSV export with deduplication
├── view_data.py               # Data viewing utility
├── add_sample_data.py         # Add sample business statements
├── requirements.txt            # Python dependencies
├── recordings.db              # SQLite database
├── recordings_export.csv      # Exported recordings
├── analysis_history_export.csv # Exported analysis history
│
├── ml_services/
│   ├── whisper_transcriber.py # Whisper STT service with deduplication
│   ├── sentiment_analyzer.py # RoBERTa sentiment analysis
│   ├── intent_detector.py     # BART intent detection
│   └── emotion_detector.py    # HuBERT emotion recognition (hybrid)
│
├── templates/
│   └── index.html             # Main UI template
│
├── static/
│   ├── css/
│   │   └── style.css          # Minimal UI styling
│   └── js/
│       └── app.js             # Frontend logic & WebSocket
│
└── Documentation/
    ├── README.md                      # This file
    ├── CODE_SNIPPETS_DOCUMENTATION.md # Important code snippets
    └── ORANGE_DATAMINING_GUIDE.md     # Orange Data Mining workflows
```

## 🧪 Testing

### Business Test Phrases

See `BUSINESS_TEST_PHRASES.md` for 15 curated phrases covering:

- Positive/Happy emotions
- Negative/Angry emotions
- Negative/Sad emotions
- Neutral statements
- Fearful expressions
- Surprised reactions

### Example Test

1. Record: "I'm thrilled about the quarterly results!"
2. Expected:
   - **Sentiment**: POSITIVE
   - **Intent**: COMPLIMENT or INFORMATION
   - **Emotion**: HAPPY

## 🔍 Data Access

### View Database Records

```bash
python3 view_data.py              # View all recordings
python3 view_data.py history      # View analysis history
python3 view_data.py stats        # View statistics
```

### Export Data

```bash
python3 view_data.py csv          # Export to CSV files
python3 view_data.py export       # Export to JSON
```

### Add Sample Data

```bash
python3 add_sample_data.py         # Add 10 sample business statements
```

### Analyze with Orange Data Mining

The CSV files (`recordings_export.csv` and `analysis_history_export.csv`) are compatible with Orange Data Mining software for advanced analysis:

- **Time Series Analysis**: Track sentiment/emotion trends over time
- **Sentiment Distribution**: Visualize POSITIVE/NEGATIVE/NEUTRAL breakdown
- **Intent Classification**: Analyze communication patterns
- **Correlation Analysis**: Find relationships between scores

See `ORANGE_DATAMINING_GUIDE.md` for detailed workflows and use cases.

### Clear All Data

```python
python3 -c "
import sqlite3
from database import DB_PATH
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute('DELETE FROM recordings')
cursor.execute('DELETE FROM analysis_history')
conn.commit()
conn.close()
print('Data cleared!')
"
```

## 🔬 Technical Details

### ML Models Used

| Component | Model                 | Provider    | Purpose                         |
| --------- | --------------------- | ----------- | ------------------------------- |
| STT       | Whisper (base)        | OpenAI      | Speech-to-Text                  |
| Sentiment | RoBERTa-base          | HuggingFace | Text Sentiment Analysis         |
| Intent    | BART-large-mnli       | Facebook    | Zero-shot Intent Classification |
| Emotion   | HuBERT-base-superb-er | Superb      | Speech Emotion Recognition      |

### Audio Specifications

- **Sample Rate**: 16kHz (mono)
- **Format**: 16-bit PCM
- **Chunk Size**: ~4096 samples (~250ms)
- **Processing**: Every 25 chunks (6-7 seconds), keeping last 8 for continuity
- **Minimum Audio**: 3 seconds (48000 bytes) for transcription

### Performance Optimizations

- **Lazy Model Loading**: Models load on first use (not at startup)
- **Background Processing**: Audio analysis in separate threads
- **Batch Processing**: Process multiple chunks together
- **Caching**: Models stay in memory after first load

### Hybrid Emotion Detection Logic

```
IF audio_confidence < 0.4:
    → Use text-based emotion (strong preference)
ELIF audio_confidence < 0.55:
    → If text emotion in audio top-3: Use text
    → Else: Use text (still prefer text)
ELIF audio_emotion == text_emotion:
    → Use audio emotion with +20% confidence boost
ELSE (conflict):
    → If text in audio top-3: Use text (weighted)
    → Elif audio_confidence > 0.75: Use audio
    → Else: Use text if text_confidence > 0.5
```

## 🛠️ Customization

### Adjust Processing Frequency

Edit `web_app.py` line ~479:

```python
if chunk_count >= 25:  # Change this number
    # Lower = more frequent, Higher = less frequent
    # Keep last 8 chunks for continuity
```

### Add New Intent Categories

Edit `ml_services/intent_detector.py`:

```python
self.candidate_labels = [
    "question", "request", "complaint", ...
    "your_new_intent"  # Add here
]
```

### Adjust Emotion Keywords

Edit `ml_services/emotion_detector.py`:

```python
self.text_emotion_keywords = {
    'HAPPY': ['thrilled', 'excited', ...],  # Add keywords
    'SAD': ['sad', 'disappointed', ...],
    ...
}
```

## 📝 API Endpoints

### WebSocket Events

**Client → Server:**

- `start_recording`: Start new recording session (creates new database entry)
- `stop_recording`: Stop current recording (saves final transcript and analysis)
- `audio_data`: Send audio chunks (base64 encoded, 16kHz PCM)

**Server → Client:**

- `transcript_update`: Real-time analysis results (sentiment, intent, emotion, full transcript)
- `emotion_update`: Emotion detection updates (for heatmap visualization)
- `final_analysis`: Final analysis when recording stops (includes complete history)
- `recordings_updated`: Updated recordings list (real-time updates)
- `status`: Status updates (connected, recording, stopped, error)

### HTTP Endpoints

- `GET /`: Main UI page
- `GET /api/recordings`: Get all recordings (JSON)
- `GET /api/health`: Health check (model loading status)
- `POST /api/analyze`: Analyze text (sentiment + intent)
- `POST /api/test`: Test endpoint

## 🐛 Troubleshooting

### Issue: Models taking too long to load

- **Solution**: First-time download is slow. Models cache locally after first use.

### Issue: Microphone not working

- **Solution**:
  1. Check browser permissions (Settings → Privacy → Microphone)
  2. Ensure microphone is not used by another application
  3. Try refreshing the page

### Issue: No transcription appearing

- **Solution**:
  1. Check server logs for errors
  2. Ensure audio is loud enough (check microphone level)
  3. Speak clearly and avoid background noise
  4. Wait for at least 3 seconds of audio (minimum required)

### Issue: Emotion detection inaccurate

- **Solution**: The hybrid system uses text validation. Check server logs for fusion decisions.

### Issue: Repeated phrases in transcript

- **Solution**: The system includes automatic deduplication. If issues persist:
  1. Check server logs for deduplication warnings
  2. Ensure audio chunks are processed correctly (25 chunks per batch)
  3. Verify Whisper settings are correct (`condition_on_previous_text=False`)

### Issue: Recording history not showing after refresh

- **Solution**: The UI now loads recordings from database on page load. If not showing:
  1. Check database file exists (`recordings.db`)
  2. Check browser console for errors
  3. Verify WebSocket connection is established

## 📄 License

This project is open-source. Feel free to modify and use as needed.

## 📚 Documentation

- **README.md**: Main project documentation (this file)
- **CODE_SNIPPETS_DOCUMENTATION.md**: Important code snippets organized by functionality
- **ORANGE_DATAMINING_GUIDE.md**: Guide for using CSV files with Orange Data Mining

## 🙏 Acknowledgments

- OpenAI for Whisper model
- HuggingFace for Transformers library and models
- Facebook for BART model
- Superb team for HuBERT emotion recognition model

## 📞 Support

For issues or questions:

1. Check the server logs (terminal output) for detailed error messages
2. Review `CODE_SNIPPETS_DOCUMENTATION.md` for implementation details
3. See `ORANGE_DATAMINING_GUIDE.md` for data analysis workflows

---

## 🎯 Recent Updates

- ✅ Enhanced text deduplication (phrase-level and word-level)
- ✅ Improved audio chunk processing (25 chunks, keeping 8 for continuity)
- ✅ Added start_time and end_time tracking for recordings
- ✅ Intelligent CSV segment combination
- ✅ Orange Data Mining compatibility guide
- ✅ Sample data script for testing
- ✅ Improved Whisper transcription settings (prevents hallucinations)
- ✅ Real-time recording history updates

---

**Made with ❤️ using ML-Powered Audio Analysis**
