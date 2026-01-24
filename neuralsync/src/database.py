import sqlite3
import os
from datetime import datetime, timedelta

DB_FILE = "neural_sync.db"
SCHEMA_FILE = os.path.join(os.path.dirname(__file__), "../db/schema.sql")

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Checks for neural_sync.db and creates tables if missing."""
    if not os.path.exists(SCHEMA_FILE):
         raise FileNotFoundError(f"Schema file not found at {SCHEMA_FILE}")

    conn = get_db_connection()
    with open(SCHEMA_FILE, "r") as f:
        schema = f.read()
    conn.executescript(schema)
    conn.commit()
    conn.close()

def save_meeting(date, title, summary_md, raw_transcript, new_actions, resolved_ids=None):
    """
    Saves a meeting and its new action items.
    Also updates status of resolved action items.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Insert meeting
        cursor.execute(
            "INSERT INTO meetings (date, title, summary_md, raw_transcript) VALUES (?, ?, ?, ?)",
            (date, title, summary_md, raw_transcript)
        )
        meeting_id = cursor.lastrowid

        # Insert new action items
        if new_actions:
            for action in new_actions:
                cursor.execute(
                    "INSERT INTO action_items (meeting_id, task_desc, owner, due_date, status) VALUES (?, ?, ?, ?, ?)",
                    (meeting_id, action.get('task'), action.get('owner'), action.get('due_date'), 'New')
                )

        # Update resolved action items
        if resolved_ids:
            for action_id in resolved_ids:
                cursor.execute(
                    "UPDATE action_items SET status = 'Completed' WHERE id = ?",
                    (action_id,)
                )

        conn.commit()
        return meeting_id
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

def get_open_actions():
    """Returns all action items with status != 'Completed'."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM action_items WHERE status != 'Completed'")
    actions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return actions

def mark_action_completed(action_id):
    """Updates the status of an action item to 'Completed'."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE action_items SET status = 'Completed' WHERE id = ?", (action_id,))
    conn.commit()
    conn.close()

def get_recent_meetings(limit=5):
    """Returns the most recent meetings."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM meetings ORDER BY date DESC LIMIT ?", (limit,))
    meetings = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return meetings

def get_meetings_this_week():
    """Returns the count of meetings this week."""
    conn = get_db_connection()
    cursor = conn.cursor()
    # SQLite 'now' is in UTC. This is a rough check.
    # For accurate local time, we might need to handle timezones in app.
    # checking for last 7 days for simplicity or from start of week.
    # Let's do start of week (Monday).
    today = datetime.now()
    start_of_week = today - timedelta(days=today.weekday())
    start_of_week_str = start_of_week.strftime('%Y-%m-%d')

    cursor.execute("SELECT count(*) FROM meetings WHERE date >= ?", (start_of_week_str,))
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_total_open_items_count():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT count(*) FROM action_items WHERE status != 'Completed'")
    count = cursor.fetchone()[0]
    conn.close()
    return count
