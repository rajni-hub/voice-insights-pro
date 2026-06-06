"""
Database module for storing recording sessions
"""
import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Optional

DB_PATH = "recordings.db"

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
    
    # Add start_time and end_time columns if they don't exist (for existing databases)
    try:
        cursor.execute("ALTER TABLE recordings ADD COLUMN start_time TIMESTAMP")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute("ALTER TABLE recordings ADD COLUMN end_time TIMESTAMP")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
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
    
    # Add emotion columns to existing tables if they don't exist
    try:
        cursor.execute("ALTER TABLE recordings ADD COLUMN emotion TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute("ALTER TABLE recordings ADD COLUMN emotion_score REAL")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute("ALTER TABLE analysis_history ADD COLUMN emotion TEXT")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    try:
        cursor.execute("ALTER TABLE analysis_history ADD COLUMN emotion_score REAL")
    except sqlite3.OperationalError:
        pass  # Column already exists
    
    conn.commit()
    conn.close()
    print("✅ Database initialized with emotion columns")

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
    print(f"✅ Created new recording session: {recording_id} (start_time: {start_time})")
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
    
    if transcript is not None:
        update_fields.append("transcript = ?")
        values.append(transcript)
    
    if full_transcript is not None:
        update_fields.append("full_transcript = ?")
        values.append(full_transcript)
    
    if sentiment is not None:
        update_fields.append("sentiment = ?")
        values.append(sentiment)
    
    if sentiment_score is not None:
        update_fields.append("sentiment_score = ?")
        values.append(sentiment_score)
    
    if intent is not None:
        update_fields.append("intent = ?")
        values.append(intent)
    
    if intent_score is not None:
        update_fields.append("intent_score = ?")
        values.append(intent_score)
    
    if emotion is not None:
        update_fields.append("emotion = ?")
        values.append(emotion)
    
    if emotion_score is not None:
        update_fields.append("emotion_score = ?")
        values.append(emotion_score)
    
    if end_time is not None:
        update_fields.append("end_time = ?")
        values.append(end_time)
    
    if update_fields:
        # Always update updated_at timestamp
        update_fields.append("updated_at = ?")
        values.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        values.append(recording_id)
        query = f"UPDATE recordings SET {', '.join(update_fields)} WHERE id = ?"
        cursor.execute(query, values)
        conn.commit()
        print(f"✅ Updated recording #{recording_id} in database")
    
    conn.close()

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

def get_all_recordings() -> List[Dict]:
    """Get all recordings"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM recordings 
        ORDER BY created_at DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    
    recordings = []
    for row in rows:
        # sqlite3.Row supports dictionary-style access, but may not have all columns for old records
        recordings.append({
            'id': row['id'],
            'transcript': row['transcript'],
            'full_transcript': row['full_transcript'],
            'sentiment': row['sentiment'],
            'sentiment_score': row['sentiment_score'],
            'intent': row['intent'],
            'intent_score': row['intent_score'],
            'emotion': row['emotion'] if 'emotion' in row.keys() else None,
            'emotion_score': row['emotion_score'] if 'emotion_score' in row.keys() else None,
            'start_time': row['start_time'] if 'start_time' in row.keys() else row['created_at'],
            'end_time': row['end_time'] if 'end_time' in row.keys() else row['updated_at'],
            'created_at': row['created_at'],
            'updated_at': row['updated_at']
        })
    return recordings

def get_recording_history(recording_id: int) -> List[Dict]:
    """Get analysis history for a specific recording"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM analysis_history 
        WHERE recording_id = ? 
        ORDER BY timestamp ASC
    """, (recording_id,))
    rows = cursor.fetchall()
    conn.close()
    
    history = []
    for row in rows:
        history.append({
            'text_segment': row['text_segment'],
            'sentiment': row['sentiment'],
            'sentiment_score': row['sentiment_score'],
            'intent': row['intent'],
            'intent_score': row['intent_score'],
            'emotion': row['emotion'] if 'emotion' in row.keys() else None,
            'emotion_score': row['emotion_score'] if 'emotion_score' in row.keys() else None,
            'timestamp': row['timestamp']
        })
    return history

def get_recording_by_id(recording_id: int):
    """Get a specific recording by ID"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM recordings WHERE id = ?", (recording_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return None
    
    return {
        'id': row['id'],
        'transcript': row['transcript'],
        'full_transcript': row['full_transcript'],
        'sentiment': row['sentiment'],
        'sentiment_score': row['sentiment_score'],
        'intent': row['intent'],
        'intent_score': row['intent_score'],
        'emotion': row['emotion'] if 'emotion' in row.keys() else None,
        'emotion_score': row['emotion_score'] if 'emotion_score' in row.keys() else None,
        'start_time': row['start_time'] if 'start_time' in row.keys() else row['created_at'],
        'end_time': row['end_time'] if 'end_time' in row.keys() else row['updated_at'],
        'created_at': row['created_at'],
        'updated_at': row['updated_at']
    }

