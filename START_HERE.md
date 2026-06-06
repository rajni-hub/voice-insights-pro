# Real-time Audio Sentiment & Intent Analysis

## Quick Start

1. **Install dependencies:**
   ```bash
   ./venv/bin/python3 -m pip install -r requirements.txt
   ```

2. **Run the server:**
   ```bash
   ./venv/bin/python3 web_app.py 5001
   ```

3. **Open in browser:**
   ```
   http://localhost:5001
   ```

## Features

- **Real-time Audio Recording** - Click "Start Recording" to record from microphone
- **Live Transcription** - Uses Whisper ML model for speech-to-text
- **Sentiment Analysis** - Uses RoBERTa ML model (POSITIVE/NEGATIVE/NEUTRAL)
- **Intent Detection** - Uses BART ML model (QUESTION/REQUEST/COMPLIMENT/etc.)
- **Text Analysis** - Type text directly for instant analysis
- **Interactive Charts** - Visualize sentiment and intent trends over time

## ML Models Used

1. **Whisper** (OpenAI) - Speech-to-Text transcription
2. **RoBERTa** (Transformers) - Sentiment analysis  
3. **BART** (Facebook) - Intent detection

## Important Notes

- Models load automatically on first use (may take 1-2 minutes)
- For audio: Speak for at least 5-10 seconds for best results
- Check browser console (F12) for debugging information
- Server logs: Check terminal output or `/tmp/web_app_clean.log`

## Troubleshooting

- **No transcription**: Speak longer (5+ seconds), check microphone permissions
- **No sentiment/intent**: Check browser console for errors
- **Server not starting**: Ensure port 5001 is free, check dependencies

