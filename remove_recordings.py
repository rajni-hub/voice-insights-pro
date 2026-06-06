"""
Script to remove recordings with ID > 56 from database and CSV
"""
import sqlite3
from database import DB_PATH
from csv_updater import update_all_csvs

def remove_recordings_after_id(recording_id=56):
    """Remove all recordings with ID greater than the specified ID"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # First, get all recording IDs that will be deleted
    cursor.execute("SELECT id FROM recordings WHERE id > ?", (recording_id,))
    recordings_to_delete = cursor.fetchall()
    deleted_ids = [row[0] for row in recordings_to_delete]
    
    if not deleted_ids:
        print(f"✅ No recordings found with ID > {recording_id}")
        conn.close()
        return
    
    print(f"🗑️  Found {len(deleted_ids)} recordings to delete: {deleted_ids}")
    
    # Delete analysis history entries for these recordings
    for rec_id in deleted_ids:
        cursor.execute("DELETE FROM analysis_history WHERE recording_id = ?", (rec_id,))
    
    print(f"✅ Deleted analysis history for {len(deleted_ids)} recordings")
    
    # Delete the recordings
    cursor.execute("DELETE FROM recordings WHERE id > ?", (recording_id,))
    deleted_count = cursor.rowcount
    
    conn.commit()
    conn.close()
    
    print(f"✅ Deleted {deleted_count} recordings (ID > {recording_id})")
    print(f"   Deleted IDs: {deleted_ids}")
    
    # Update CSV files
    print("\n📝 Updating CSV files...")
    update_all_csvs()
    print("✅ CSV files updated!")
    
    return deleted_count

if __name__ == '__main__':
    print("=" * 60)
    print("Removing all recordings with ID > 56")
    print("=" * 60)
    print()
    
    deleted = remove_recordings_after_id(56)
    
    print()
    print("=" * 60)
    print(f"✅ Cleanup complete! Deleted {deleted} recordings")
    print("=" * 60)


