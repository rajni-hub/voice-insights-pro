"""
Script to combine consecutive transcript rows from the same recording into complete sentences
"""
import csv
import os
from datetime import datetime

HISTORY_CSV = 'analysis_history_export.csv'

def combine_consecutive_transcripts():
    """Combine consecutive transcript rows from the same recording into sentences"""
    if not os.path.exists(HISTORY_CSV):
        print(f"❌ {HISTORY_CSV} not found")
        return
    
    # Read all entries
    entries = []
    with open(HISTORY_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            entries.append(row)
    
    if not entries:
        print("No entries to process")
        return
    
    # Group entries by recording_id
    combined_entries = []
    current_group = None
    
    for entry in entries:
        recording_id = entry.get('recording_id', '')
        text_segment = entry.get('text_segment', '').strip()
        
        # Skip empty text segments
        if not text_segment:
            continue
        
        # If this is a new recording_id, start a new group
        if current_group is None or current_group['recording_id'] != recording_id:
            # Save previous group if exists
            if current_group is not None:
                combined_entries.append(current_group)
            
            # Start new group
            current_group = {
                'recording_id': recording_id,
                'timestamp': entry.get('timestamp', ''),
                'text_segment': text_segment,
                'sentiment': entry.get('sentiment', ''),
                'sentiment_score': float(entry.get('sentiment_score', 0) or 0),
                'intent': entry.get('intent', ''),
                'intent_score': float(entry.get('intent_score', 0) or 0),
                'emotion': entry.get('emotion', ''),
                'emotion_score': float(entry.get('emotion_score', 0) or 0),
                'count': 1  # Track how many segments combined
            }
        else:
            # Same recording_id - combine with current group
            # Combine text segments
            current_text = current_group['text_segment']
            if text_segment and text_segment not in current_text:
                # Add space if needed
                if current_text and not current_text.endswith(' ') and not text_segment.startswith(' '):
                    current_group['text_segment'] = current_text + ' ' + text_segment
                else:
                    current_group['text_segment'] = current_text + text_segment
            
            # Update timestamp to the latest one
            current_group['timestamp'] = entry.get('timestamp', current_group['timestamp'])
            
            # Use the sentiment/intent/emotion with highest confidence
            new_sentiment_score = float(entry.get('sentiment_score', 0) or 0)
            if new_sentiment_score > current_group['sentiment_score']:
                current_group['sentiment'] = entry.get('sentiment', '')
                current_group['sentiment_score'] = new_sentiment_score
            
            new_intent_score = float(entry.get('intent_score', 0) or 0)
            if new_intent_score > current_group['intent_score']:
                current_group['intent'] = entry.get('intent', '')
                current_group['intent_score'] = new_intent_score
            
            new_emotion_score = float(entry.get('emotion_score', 0) or 0)
            if new_emotion_score > current_group['emotion_score']:
                current_group['emotion'] = entry.get('emotion', '')
                current_group['emotion_score'] = new_emotion_score
            
            current_group['count'] += 1
    
    # Don't forget the last group
    if current_group is not None:
        combined_entries.append(current_group)
    
    # Write combined entries back to CSV
    fieldnames = [
        'recording_id', 'timestamp', 'text_segment',
        'sentiment', 'sentiment_score', 'intent', 'intent_score',
        'emotion', 'emotion_score'
    ]
    
    with open(HISTORY_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        
        for entry in combined_entries:
            writer.writerow({
                'recording_id': entry['recording_id'],
                'timestamp': entry['timestamp'],
                'text_segment': entry['text_segment'],
                'sentiment': entry['sentiment'],
                'sentiment_score': entry['sentiment_score'],
                'intent': entry['intent'],
                'intent_score': entry['intent_score'],
                'emotion': entry['emotion'],
                'emotion_score': entry['emotion_score']
            })
    
    print(f"✅ Combined {len(entries)} entries into {len(combined_entries)} sentences")
    print(f"   Reduced by {len(entries) - len(combined_entries)} entries ({((len(entries) - len(combined_entries)) / len(entries) * 100):.1f}%)")

if __name__ == '__main__':
    print("=" * 60)
    print("Combining consecutive transcript rows into sentences")
    print("=" * 60)
    print()
    combine_consecutive_transcripts()


