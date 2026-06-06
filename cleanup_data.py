"""
Utility script to clean up unnecessary/nonsensical recordings and analysis entries
"""
import sqlite3
import re
from database import DB_PATH

def is_valid_transcript(text):
    """Check if a transcript is meaningful"""
    if not text or not text.strip():
        return False
    
    text = text.strip()
    
    # Filter out very short transcripts (less than 3 characters)
    if len(text) < 3:
        return False
    
    # Filter out transcripts that are just repeated single characters/patterns
    # e.g., "H-H-E-T-N-A-N-O-O-O-O-O..."
    if re.search(r'([A-Z]-\s*){5,}', text):
        return False
    
    # Filter out transcripts with repeated single characters with dashes or no spaces
    # Check if text has pattern like "H-H-E-T-N-A-N-O-O-O-O"
    dash_count = text.count('-')
    if dash_count > 5:
        # If more than 5 dashes and mostly single letters, likely noise
        single_char_pattern = re.findall(r'\b[A-Z]-\s*', text)
        if len(single_char_pattern) > 5:
            return False
        # Also check pattern without word boundaries
        if re.search(r'[A-Z]-[A-Z]-', text) and dash_count > 10:
            return False
    
    # Filter out transcripts with excessive single-letter-dash patterns
    if re.search(r'([A-Z]-){8,}', text):
        return False
    
    # Filter out transcripts that are just repeated single characters/words
    words = text.split()
    if len(words) > 0:
        unique_words = set(word.lower().strip('.,!?;:') for word in words)
        # If more than 70% of words are the same, likely noise
        if len(unique_words) / len(words) < 0.3 and len(words) > 5:
            return False
    
    # Filter out transcripts with too many repeated patterns (e.g., "uh uh uh")
    repeated_pattern = re.search(r'(\b\w+\b)(?:\s+\1){3,}', text.lower())
    if repeated_pattern:
        return False
    
    # Filter out transcripts that are mostly punctuation or numbers
    alphanumeric_chars = sum(1 for c in text if c.isalnum())
    if len(text) > 10 and alphanumeric_chars / len(text) < 0.3:
        return False
    
    # Filter out transcripts with suspicious patterns (e.g., all caps repeated words)
    if text.isupper() and len(text.split()) < 3:
        return False
    
    # Filter out transcripts with excessive repetition of phrases
    # Check for patterns like "word word word" appearing 3+ times
    phrase_pattern = re.search(r'(\b\w+\s+\w+\b)(?:\s+\1){2,}', text.lower())
    if phrase_pattern:
        return False
    
    # Filter out transcripts that are mostly repetitive nonsense
    # e.g., "So you have to review the fifth or fifth? What is your name? My name is... My name is..."
    if len(words) > 10:
        # Count repeated 2-word phrases
        phrases = {}
        for i in range(len(words) - 1):
            phrase = f"{words[i].lower().strip('.,!?;:')} {words[i+1].lower().strip('.,!?;:')}"
            phrases[phrase] = phrases.get(phrase, 0) + 1
        
        # If any 2-word phrase appears 3+ times, likely repetitive
        max_phrase_count = max(phrases.values()) if phrases else 0
        if max_phrase_count >= 3:
            return False
        
        # Also check for repeated 3-word phrases (e.g., "My name is" appearing twice)
        three_word_phrases = {}
        for i in range(len(words) - 2):
            phrase = f"{words[i].lower().strip('.,!?;:')} {words[i+1].lower().strip('.,!?;:')} {words[i+2].lower().strip('.,!?;:')}"
            three_word_phrases[phrase] = three_word_phrases.get(phrase, 0) + 1
        
        max_three_word_count = max(three_word_phrases.values()) if three_word_phrases else 0
        if max_three_word_count >= 2 and len(words) < 40:
            return False
    
    return True

def clean_recordings():
    """Remove recordings with invalid/empty transcripts"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Get all recordings
    cursor.execute("SELECT id, transcript, full_transcript FROM recordings")
    recordings = cursor.fetchall()
    
    deleted_count = 0
    deleted_ids = []
    
    for rec_id, transcript, full_transcript in recordings:
        text = full_transcript or transcript or ""
        
        if not is_valid_transcript(text):
            # Delete the recording and its analysis history if transcript is invalid
            cursor.execute("DELETE FROM analysis_history WHERE recording_id = ?", (rec_id,))
            cursor.execute("DELETE FROM recordings WHERE id = ?", (rec_id,))
            deleted_count += 1
            deleted_ids.append(rec_id)
            print(f"🗑️  Deleted recording #{rec_id}: Invalid transcript - '{text[:50]}...'")
    
    conn.commit()
    conn.close()
    
    print(f"\n✅ Cleanup complete! Deleted {deleted_count} invalid recordings")
    if deleted_ids:
        print(f"   Deleted IDs: {deleted_ids}")
    return deleted_count

def clean_analysis_history():
    """Remove analysis history entries with invalid text segments"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Get all analysis entries
    cursor.execute("SELECT id, text_segment FROM analysis_history")
    entries = cursor.fetchall()
    
    deleted_count = 0
    
    for entry_id, text_segment in entries:
        if not is_valid_transcript(text_segment):
            cursor.execute("DELETE FROM analysis_history WHERE id = ?", (entry_id,))
            deleted_count += 1
    
    conn.commit()
    conn.close()
    
    print(f"✅ Cleaned {deleted_count} invalid analysis history entries")
    return deleted_count

def cleanup_all():
    """Clean both recordings and analysis history"""
    print("🧹 Starting data cleanup...")
    print("=" * 60)
    
    # Clean analysis history first (so we don't have orphaned entries)
    analysis_deleted = clean_analysis_history()
    
    # Then clean recordings
    recordings_deleted = clean_recordings()
    
    print("=" * 60)
    print(f"✅ Total cleanup complete!")
    print(f"   • Deleted {recordings_deleted} invalid recordings")
    print(f"   • Deleted {analysis_deleted} invalid analysis entries")
    
    # Update CSVs
    from csv_updater import update_all_csvs
    print("\n📝 Updating CSV files...")
    update_all_csvs()
    print("✅ CSV files updated!")

if __name__ == '__main__':
    cleanup_all()
