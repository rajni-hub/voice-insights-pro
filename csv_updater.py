"""
Real-time CSV updater for recordings
"""
import csv
import os
import re
from datetime import datetime
from database import DB_PATH
import sqlite3

RECORDINGS_CSV = 'recordings_export.csv'
HISTORY_CSV = 'analysis_history_export.csv'

def ensure_csv_headers():
    """Ensure CSV files exist with headers"""
        # Ensure recordings CSV exists with headers
    if not os.path.exists(RECORDINGS_CSV) or os.path.getsize(RECORDINGS_CSV) == 0:
        with open(RECORDINGS_CSV, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'id', 'start_time', 'end_time', 'full_transcript',
                'sentiment', 'sentiment_score', 'intent', 'intent_score',
                'emotion', 'emotion_score'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
    
    # Ensure history CSV exists with headers
    if not os.path.exists(HISTORY_CSV) or os.path.getsize(HISTORY_CSV) == 0:
        with open(HISTORY_CSV, 'w', newline='', encoding='utf-8') as f:
            fieldnames = [
                'recording_id', 'timestamp', 'text_segment',
                'sentiment', 'sentiment_score', 'intent', 'intent_score',
                'emotion', 'emotion_score'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()

def update_recordings_csv(recording_id=None):
    """Update recordings CSV with latest data from database"""
    try:
        ensure_csv_headers()
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if recording_id:
            # Update specific recording
            cursor.execute("SELECT * FROM recordings WHERE id = ?", (recording_id,))
            recordings = cursor.fetchall()
        else:
            # Update all recordings
            cursor.execute("SELECT * FROM recordings ORDER BY created_at DESC")
            recordings = cursor.fetchall()
        
        # Read existing CSV to preserve data
        existing_ids = set()
        if os.path.exists(RECORDINGS_CSV):
            with open(RECORDINGS_CSV, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                existing_ids = {int(row['id']) for row in reader if row['id'].isdigit()}
        
        # Write all recordings to CSV
        fieldnames = [
            'id', 'start_time', 'end_time', 'full_transcript',
            'sentiment', 'sentiment_score', 'intent', 'intent_score',
            'emotion', 'emotion_score'
        ]
        
        # Collect all recordings from DB
        cursor.execute("SELECT * FROM recordings ORDER BY created_at DESC")
        all_recordings = cursor.fetchall()
        
        with open(RECORDINGS_CSV, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for rec in all_recordings:
                # Use start_time/end_time if available, otherwise fallback to created_at/updated_at
                # sqlite3.Row uses dictionary-style access, not .get()
                start_time = rec['start_time'] if 'start_time' in rec.keys() and rec['start_time'] else (rec['created_at'] if 'created_at' in rec.keys() else '')
                end_time = rec['end_time'] if 'end_time' in rec.keys() and rec['end_time'] else (rec['updated_at'] if 'updated_at' in rec.keys() else '')
                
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
                    'intent': rec['intent'] or '',
                    'intent_score': rec['intent_score'] or 0.0,
                    'emotion': rec['emotion'] if 'emotion' in rec.keys() else '',
                    'emotion_score': rec['emotion_score'] if 'emotion_score' in rec.keys() else 0.0
                })
        
        conn.close()
        print(f"✅ Updated {RECORDINGS_CSV} ({len(all_recordings)} recordings)")
        
    except Exception as e:
        print(f"❌ Error updating recordings CSV: {e}")
        import traceback
        traceback.print_exc()

def remove_repeated_phrases(text):
    """Remove repeated phrases and sentences from text"""
    if not text:
        return text
    
    # First, handle simple word-level repetitions (e.g., "business is a business")
    words = text.split()
    if len(words) > 2:
        # Remove consecutive duplicate words and close duplicates
        cleaned_words = []
        for i, word in enumerate(words):
            # Remove punctuation for comparison
            word_clean = word.lower().strip('.,!?;:')
            if i == 0:
                cleaned_words.append(word)
            else:
                prev_word_clean = cleaned_words[-1].lower().strip('.,!?;:')
                # Skip if exact duplicate of previous word
                if word_clean == prev_word_clean:
                    continue
                # Check if word appears in recent words (last 5 words) - increased window
                recent_words = [w.lower().strip('.,!?;:') for w in cleaned_words[-5:]]
                if word_clean in recent_words and len(word_clean) > 2:  # For words longer than 2 chars
                    continue
                cleaned_words.append(word)
        text = ' '.join(cleaned_words)
    
    # Remove nonsensical phrases that are likely Whisper hallucinations
    # These are patterns that don't make sense and appear to be transcription errors
    nonsensical_patterns = [
        r'\bFind on the\b.*?\bobjectives\b',  # "Find on the objectives"
        r'\bexpect it\b.*?\boutcomes\b',  # "expect it outcomes"
        r'\bthe the\b',  # "the the"
        r'\band and\b',  # "and and"
        r'\bis is\b',  # "is is"
        r'\bto to\b',  # "to to"
        r'\bof of\b',  # "of of"
        r'\bfor for\b',  # "for for"
        r'\bthat that\b',  # "that that"
        r'\bwe we\b',  # "we we"
        r'\bare are\b',  # "are are"
    ]
    
    for pattern in nonsensical_patterns:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    # Remove very short fragments that don't make sense (less than 3 words)
    sentences = re.split(r'[.!?]\s+', text)
    cleaned_sentences = []
    for sentence in sentences:
        sentence = sentence.strip()
        words_in_sentence = sentence.split()
        # Skip very short fragments (less than 3 words) unless they're meaningful
        if len(words_in_sentence) >= 3:
            cleaned_sentences.append(sentence)
        elif len(words_in_sentence) == 2:
            # Keep 2-word phrases only if they're common phrases
            common_two_word = ['we might', 'to stay', 'let us', 'we need', 'we should', 'we can', 'we will']
            if any(sentence.lower().startswith(phrase) for phrase in common_two_word):
                cleaned_sentences.append(sentence)
        elif len(words_in_sentence) == 1 and words_in_sentence[0].lower() not in ['the', 'a', 'an', 'and', 'or', 'but', 'is', 'are', 'was', 'were']:
            # Keep single words if they're not common stop words
            cleaned_sentences.append(sentence)
    
    if cleaned_sentences:
        text = '. '.join(cleaned_sentences)
    
    # Remove partial/fragment phrases that are likely incorrect
    # Look for patterns like "Find on the" or "expect it" that don't make grammatical sense
    fragment_patterns = [
        r'\bFind on\b',  # "Find on" - incomplete
        r'\bexpect it\b',  # "expect it" without proper context
        r'\bon the\s+\w+\s+and\s+expect\s+it',  # "on the X and expect it"
    ]
    
    for pattern in fragment_patterns:
        text = re.sub(pattern, '', text, flags=re.IGNORECASE)
    
    # Split into sentences/phrases (handle multiple delimiters)
    sentences = re.split(r'[.!?]\s+', text)
    if len(sentences) == 1:
        # If no sentence endings, split by common patterns or check for repeated phrases
        sentences = re.split(r'(?:\s+and\s+|\s+,\s+)', text)
        if len(sentences) == 1:
            # No clear splits, check for repeated phrases directly
            words = text.split()
            if len(words) > 4:
                # Look for repeated 3-6 word phrases (increased range)
                for phrase_len in range(6, 2, -1):
                    phrases = []
                    for i in range(len(words) - phrase_len + 1):
                        phrase = ' '.join(words[i:i+phrase_len]).lower()
                        phrases.append((phrase, i))
                    
                    # Find duplicates
                    seen_phrases = {}
                    for phrase, pos in phrases:
                        if phrase in seen_phrases:
                            # Found duplicate, remove the second occurrence
                            dup_pos = seen_phrases[phrase]
                            if pos > dup_pos:  # Remove later occurrence
                                # Remove from words
                                words = words[:pos] + words[pos+phrase_len:]
                                break
                        else:
                            seen_phrases[phrase] = pos
                    if len(words) < len(text.split()):
                        break
                text = ' '.join(words)
                sentences = [text]
    
    seen = []
    result_sentences = []
    
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        
        # Normalize for comparison (lowercase, remove extra spaces)
        normalized = re.sub(r'\s+', ' ', sentence.lower().strip())
        
        # Skip very short sentences
        if len(normalized.split()) < 2:
            continue
        
        # Check if this sentence is similar to any we've seen
        is_duplicate = False
        is_fragment = False
        
        # Check if sentence is a fragment/nonsensical phrase
        sentence_lower = normalized.lower()
        fragment_indicators = [
            'find on the',  # "Find on the objectives"
            'expect it',  # "expect it outcomes"
            'the the',  # "the the"
            'and and',  # "and and"
        ]
        
        for indicator in fragment_indicators:
            if indicator in sentence_lower:
                is_fragment = True
                break
        
        # Skip fragments
        if is_fragment:
            continue
        
        for seen_sentence in seen:
            # Exact match
            if normalized == seen_sentence:
                is_duplicate = True
                break
            
            # Check if sentences are very similar (check for high overlap)
            if len(normalized) > 10 and len(seen_sentence) > 10:
                # Check if sentences start similarly (common pattern)
                if normalized.startswith(seen_sentence[:30]) or seen_sentence.startswith(normalized[:30]):
                    # Check word overlap
                    seen_words = set(re.findall(r'\b\w+\b', seen_sentence))
                    current_words = set(re.findall(r'\b\w+\b', normalized))
                    if seen_words and current_words:
                        overlap = len(seen_words & current_words) / max(len(seen_words), len(current_words))
                        if overlap > 0.65:  # Lowered threshold to catch more duplicates (65% vs 70%)
                            is_duplicate = True
                            break
                
                # Check if one contains the other
                if normalized in seen_sentence or seen_sentence in normalized:
                    seen_words = set(re.findall(r'\b\w+\b', seen_sentence))
                    current_words = set(re.findall(r'\b\w+\b', normalized))
                    if seen_words and current_words:
                        overlap = len(seen_words & current_words) / max(len(seen_words), len(current_words))
                        if overlap > 0.70:  # More than 70% word overlap
                            is_duplicate = True
                            break
        
        if not is_duplicate and not is_fragment:
            seen.append(normalized)
            result_sentences.append(sentence)
    
    # Join sentences back together
    if not result_sentences:
        return text
    
    result = ' '.join(result_sentences)
    
    # Final cleanup: remove repeated phrases within the text (3+ word phrases)
    words = result.split()
    if len(words) > 6:
        # Check for repeated phrases
        for phrase_len in range(6, 2, -1):  # Check 6-word, 5-word, 4-word, 3-word phrases
            phrases = {}
            for i in range(len(words) - phrase_len + 1):
                phrase = ' '.join(words[i:i+phrase_len]).lower()
                if phrase in phrases:
                    phrases[phrase].append(i)
                else:
                    phrases[phrase] = [i]
            
            # Find phrases that appear multiple times
            for phrase, positions in phrases.items():
                if len(positions) > 1:
                    # Remove all but the first occurrence (start from end to maintain indices)
                    positions_to_remove = sorted(positions[1:], reverse=True)
                    for pos in positions_to_remove:
                        words = words[:pos] + words[pos+phrase_len:]
                        if not words:
                            break
                    result = ' '.join(words)
                    break
    
    # Remove extra spaces
    result = re.sub(r'\s+', ' ', result).strip()
    
    return result

def combine_consecutive_segments(entries):
    """Combine consecutive transcript segments from the same recording into complete sentences"""
    if not entries:
        return []
    
    combined = []
    current_group = None
    
    for entry in entries:
        recording_id = entry['recording_id']
        text_segment = (entry['text_segment'] or '').strip()
        
        # Skip empty segments
        if not text_segment:
            continue
        
        # If new recording_id, save previous group and start new one
        if current_group is None or current_group['recording_id'] != recording_id:
            if current_group is not None:
                # Clean up repeated phrases before saving
                current_group['text_segment'] = remove_repeated_phrases(current_group['text_segment'])
                combined.append(current_group)
            
            current_group = {
                'recording_id': recording_id,
                'timestamp': entry['timestamp'],
                'text_segment': text_segment,
                'sentiment': entry['sentiment'] or '',
                'sentiment_score': float(entry['sentiment_score'] or 0),
                'intent': entry['intent'] or '',
                'intent_score': float(entry['intent_score'] or 0),
                'emotion': entry['emotion'] if 'emotion' in entry.keys() else '',
                'emotion_score': float(entry['emotion_score'] or 0) if 'emotion_score' in entry.keys() else 0.0
            }
        else:
            # Same recording_id - combine text segments intelligently
            current_text = current_group['text_segment'].strip()
            new_text = text_segment.strip()
            
            if not new_text:
                continue
            
            # Check for duplicates or overlapping content
            current_lower = current_text.lower()
            new_lower = new_text.lower()
            
            # If new text is already in current text (or vice versa), skip or merge smartly
            if new_lower in current_lower:
                # New text is already contained, skip it
                continue
            elif current_lower in new_lower:
                # Current text is contained in new text, replace it
                current_group['text_segment'] = new_text
            else:
                # Check if they overlap at the edges
                # Try to find where new text should be appended
                overlap = False
                for i in range(min(len(current_text), len(new_text)), 0, -1):
                    if current_text[-i:].lower() == new_text[:i].lower():
                        # Found overlap, merge without duplication
                        current_group['text_segment'] = current_text + new_text[i:]
                        overlap = True
                        break
                
                if not overlap:
                    # No overlap, add with space
                    if current_text and not current_text[-1] in '.,!?;: ' and not new_text[0] in '.,!?;: ':
                        current_group['text_segment'] = current_text + ' ' + new_text
                    else:
                        current_group['text_segment'] = current_text + new_text
            
            # Update timestamp to latest
            current_group['timestamp'] = entry['timestamp']
            
            # Use highest confidence scores
            new_sentiment_score = float(entry['sentiment_score'] or 0)
            if new_sentiment_score > current_group['sentiment_score']:
                current_group['sentiment'] = entry['sentiment'] or ''
                current_group['sentiment_score'] = new_sentiment_score
            
            new_intent_score = float(entry['intent_score'] or 0)
            if new_intent_score > current_group['intent_score']:
                current_group['intent'] = entry['intent'] or ''
                current_group['intent_score'] = new_intent_score
            
            new_emotion_score = float(entry['emotion_score'] or 0) if 'emotion_score' in entry.keys() else 0.0
            if new_emotion_score > current_group['emotion_score']:
                current_group['emotion'] = entry['emotion'] if 'emotion' in entry.keys() else ''
                current_group['emotion_score'] = new_emotion_score
    
    # Don't forget last group - clean it up too
    if current_group is not None:
        current_group['text_segment'] = remove_repeated_phrases(current_group['text_segment'])
        combined.append(current_group)
    
    return combined

def update_history_csv(recording_id=None):
    """Update analysis history CSV with latest data from database (with combined segments)"""
    try:
        ensure_csv_headers()
        
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Collect all history from DB, ordered by recording_id and timestamp
        cursor.execute("SELECT * FROM analysis_history ORDER BY recording_id ASC, timestamp ASC")
        all_entries = cursor.fetchall()
        
        if not all_entries:
            conn.close()
            return
        
        # Convert to list of dicts for easier processing
        entries_list = []
        for entry in all_entries:
            if entry['timestamp']:
                # Convert Unix timestamp to local system time
                dt = datetime.fromtimestamp(entry['timestamp'])
                timestamp_str = dt.strftime('%Y-%m-%d %H:%M:%S')
            else:
                timestamp_str = ''
            
            entries_list.append({
                'recording_id': entry['recording_id'],
                'timestamp': timestamp_str,
                'text_segment': entry['text_segment'] or '',
                'sentiment': entry['sentiment'] or '',
                'sentiment_score': entry['sentiment_score'] or 0.0,
                'intent': entry['intent'] or '',
                'intent_score': entry['intent_score'] or 0.0,
                'emotion': entry['emotion'] if 'emotion' in entry.keys() else '',
                'emotion_score': entry['emotion_score'] if 'emotion_score' in entry.keys() else 0.0
            })
        
        # Combine consecutive segments from same recording
        combined_entries = combine_consecutive_segments(entries_list)
        
        # Write combined entries to CSV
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
        
        conn.close()
        reduction = len(all_entries) - len(combined_entries)
        print(f"✅ Updated {HISTORY_CSV} ({len(combined_entries)} combined entries from {len(all_entries)} original)")
        if reduction > 0:
            print(f"   Combined {reduction} entries ({reduction/len(all_entries)*100:.1f}% reduction)")
        
    except Exception as e:
        print(f"❌ Error updating history CSV: {e}")
        import traceback
        traceback.print_exc()

def update_csv_for_recording(recording_id):
    """Update both CSVs for a specific recording"""
    update_recordings_csv(recording_id)
    update_history_csv(recording_id)

def update_all_csvs():
    """Update both CSV files with all data"""
    update_recordings_csv()
    update_history_csv()

