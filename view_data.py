#!/usr/bin/env python3
"""
Script to view all stored data in the recordings database
"""
import sqlite3
import json
import csv
from datetime import datetime
from database import DB_PATH

def view_recordings():
    """View all recordings from the database"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get all recordings
    cursor.execute("SELECT * FROM recordings ORDER BY created_at DESC")
    recordings = cursor.fetchall()
    
    print("\n" + "="*80)
    print("📚 ALL RECORDINGS IN DATABASE")
    print("="*80)
    print(f"Total Recordings: {len(recordings)}\n")
    
    if len(recordings) == 0:
        print("No recordings found in database.")
        conn.close()
        return
    
    for idx, rec in enumerate(recordings, 1):
        print(f"\n{'─'*80}")
        print(f"Recording #{rec['id']} ({idx}/{len(recordings)})")
        print(f"{'─'*80}")
        print(f"📅 Created:    {rec['created_at']}")
        print(f"🔄 Updated:    {rec['updated_at']}")
        print(f"📝 Transcript: {rec['full_transcript'] or rec['transcript'] or 'No transcript'}")
        print(f"")
        print(f"Analysis:")
        print(f"  😊 Sentiment: {rec['sentiment'] or 'N/A'} ({rec['sentiment_score']*100 if rec['sentiment_score'] else 0:.1f}%)")
        print(f"  🎯 Intent:    {rec['intent'] or 'N/A'} ({rec['intent_score']*100 if rec['intent_score'] else 0:.1f}%)")
        print(f"  🎭 Emotion:   {rec['emotion'] or 'N/A'} ({rec['emotion_score']*100 if rec['emotion_score'] else 0:.1f}%)")
        
        # Get analysis history for this recording
        cursor.execute("""
            SELECT * FROM analysis_history 
            WHERE recording_id = ? 
            ORDER BY timestamp ASC
        """, (rec['id'],))
        history = cursor.fetchall()
        
        if history:
            print(f"\n  📊 Analysis History ({len(history)} entries):")
            for i, entry in enumerate(history[:5], 1):  # Show first 5
                print(f"    {i}. [{entry['text_segment'][:50]}...]")
                print(f"       Sentiment: {entry['sentiment']}, Intent: {entry['intent']}, Emotion: {entry['emotion']}")
            if len(history) > 5:
                print(f"    ... and {len(history) - 5} more entries")
    
    conn.close()
    print(f"\n{'='*80}\n")

def view_analysis_history():
    """View all analysis history entries"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM analysis_history ORDER BY timestamp DESC LIMIT 20")
    entries = cursor.fetchall()
    
    print("\n" + "="*80)
    print("📊 RECENT ANALYSIS HISTORY (Last 20 entries)")
    print("="*80)
    
    for entry in entries:
        timestamp = datetime.fromtimestamp(entry['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
        print(f"\n[{timestamp}] Recording #{entry['recording_id']}")
        print(f"  Text: {entry['text_segment'][:60]}...")
        print(f"  Sentiment: {entry['sentiment']} ({entry['sentiment_score']*100:.1f}%)")
        print(f"  Intent: {entry['intent']} ({entry['intent_score']*100:.1f}%)")
        print(f"  Emotion: {entry['emotion']} ({entry['emotion_score']*100:.1f}%)")
    
    conn.close()
    print(f"\n{'='*80}\n")

def export_to_json():
    """Export all data to JSON file"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get all recordings
    cursor.execute("SELECT * FROM recordings ORDER BY created_at DESC")
    recordings = cursor.fetchall()
    
    data = {
        'recordings': [],
        'total_count': len(recordings)
    }
    
    for rec in recordings:
        recording_data = {
            'id': rec['id'],
            'created_at': rec['created_at'],
            'updated_at': rec['updated_at'],
            'full_transcript': rec['full_transcript'],
            'sentiment': rec['sentiment'],
            'sentiment_score': rec['sentiment_score'],
            'intent': rec['intent'],
            'intent_score': rec['intent_score'],
            'emotion': rec['emotion'],
            'emotion_score': rec['emotion_score'],
            'analysis_history': []
        }
        
        # Get history for this recording
        cursor.execute("""
            SELECT * FROM analysis_history 
            WHERE recording_id = ? 
            ORDER BY timestamp ASC
        """, (rec['id'],))
        history = cursor.fetchall()
        
        for entry in history:
            recording_data['analysis_history'].append({
                'text_segment': entry['text_segment'],
                'sentiment': entry['sentiment'],
                'sentiment_score': entry['sentiment_score'],
                'intent': entry['intent'],
                'intent_score': entry['intent_score'],
                'emotion': entry['emotion'],
                'emotion_score': entry['emotion_score'],
                'timestamp': entry['timestamp']
            })
        
        data['recordings'].append(recording_data)
    
    conn.close()
    
    # Write to JSON file
    output_file = 'recordings_export.json'
    with open(output_file, 'w') as f:
        json.dump(data, f, indent=2)
    
    print(f"\n✅ Data exported to: {output_file}")
    print(f"   Total recordings: {len(data['recordings'])}")
    print(f"   Total analysis entries: {sum(len(r['analysis_history']) for r in data['recordings'])}\n")

def export_to_csv():
    """Export all data to CSV files"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Get all recordings
    cursor.execute("SELECT * FROM recordings ORDER BY created_at DESC")
    recordings = cursor.fetchall()
    
    if len(recordings) == 0:
        print("\n⚠️ No recordings found in database.\n")
        conn.close()
        return
    
    # Export recordings to CSV
    recordings_file = 'recordings_export.csv'
    with open(recordings_file, 'w', newline='', encoding='utf-8') as f:
        fieldnames = [
            'id', 'created_at', 'updated_at', 'full_transcript', 
            'sentiment', 'sentiment_score', 'intent', 'intent_score',
            'emotion', 'emotion_score'
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for rec in recordings:
            writer.writerow({
                'id': rec['id'],
                'created_at': rec['created_at'],
                'updated_at': rec['updated_at'],
                'full_transcript': rec['full_transcript'] or rec['transcript'] or '',
                'sentiment': rec['sentiment'] or '',
                'sentiment_score': rec['sentiment_score'] or 0.0,
                'intent': rec['intent'] or '',
                'intent_score': rec['intent_score'] or 0.0,
                'emotion': rec['emotion'] or '',
                'emotion_score': rec['emotion_score'] or 0.0
            })
    
    print(f"✅ Recordings exported to: {recordings_file}")
    print(f"   Total recordings: {len(recordings)}")
    
    # Export analysis history to CSV
    cursor.execute("SELECT * FROM analysis_history ORDER BY timestamp DESC")
    history_entries = cursor.fetchall()
    
    if history_entries:
        history_file = 'analysis_history_export.csv'
        with open(history_file, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'recording_id', 'timestamp', 'text_segment',
                'sentiment', 'sentiment_score', 'intent', 'intent_score',
                'emotion', 'emotion_score'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for entry in history_entries:
                timestamp_str = datetime.fromtimestamp(entry['timestamp']).strftime('%Y-%m-%d %H:%M:%S') if entry['timestamp'] else ''
                writer.writerow({
                    'recording_id': entry['recording_id'],
                    'timestamp': timestamp_str,
                    'text_segment': entry['text_segment'] or '',
                    'sentiment': entry['sentiment'] or '',
                    'sentiment_score': entry['sentiment_score'] or 0.0,
                    'intent': entry['intent'] or '',
                    'intent_score': entry['intent_score'] or 0.0,
                    'emotion': entry['emotion'] or '',
                    'emotion_score': entry['emotion_score'] or 0.0
                })
        
        print(f"✅ Analysis history exported to: {history_file}")
        print(f"   Total analysis entries: {len(history_entries)}")
    else:
        print("⚠️ No analysis history entries found")
    
    conn.close()
    print("\n✅ CSV export complete! Files can be opened in Excel or Google Sheets.\n")

def show_statistics():
    """Show statistics about stored data"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM recordings")
    total_recordings = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM analysis_history")
    total_entries = cursor.fetchone()[0]
    
    cursor.execute("SELECT AVG(LENGTH(full_transcript)) FROM recordings WHERE full_transcript IS NOT NULL")
    avg_length = cursor.fetchone()[0] or 0
    
    cursor.execute("""
        SELECT sentiment, COUNT(*) 
        FROM recordings 
        WHERE sentiment IS NOT NULL 
        GROUP BY sentiment
    """)
    sentiment_counts = dict(cursor.fetchall())
    
    cursor.execute("""
        SELECT intent, COUNT(*) 
        FROM recordings 
        WHERE intent IS NOT NULL 
        GROUP BY intent
    """)
    intent_counts = dict(cursor.fetchall())
    
    cursor.execute("""
        SELECT emotion, COUNT(*) 
        FROM recordings 
        WHERE emotion IS NOT NULL 
        GROUP BY emotion
    """)
    emotion_counts = dict(cursor.fetchall())
    
    print("\n" + "="*80)
    print("📈 DATABASE STATISTICS")
    print("="*80)
    print(f"Total Recordings:      {total_recordings}")
    print(f"Total Analysis Entries: {total_entries}")
    print(f"Avg Transcript Length: {avg_length:.0f} characters")
    print(f"\nSentiment Distribution:")
    for sentiment, count in sentiment_counts.items():
        print(f"  {sentiment}: {count}")
    print(f"\nIntent Distribution:")
    for intent, count in intent_counts.items():
        print(f"  {intent}: {count}")
    print(f"\nEmotion Distribution:")
    for emotion, count in emotion_counts.items():
        print(f"  {emotion}: {count}")
    print(f"\n{'='*80}\n")
    
    conn.close()

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "history":
            view_analysis_history()
        elif command == "export" or command == "json":
            export_to_json()
        elif command == "csv":
            export_to_csv()
        elif command == "stats":
            show_statistics()
        else:
            print(f"Unknown command: {command}")
            print("\nUsage:")
            print("  python3 view_data.py              # View all recordings")
            print("  python3 view_data.py history     # View analysis history")
            print("  python3 view_data.py stats       # View statistics")
            print("  python3 view_data.py csv        # Export to CSV files")
            print("  python3 view_data.py export      # Export to JSON file")
    else:
        view_recordings()
        show_statistics()

