import sqlite3
import os
from datetime import datetime, timedelta
import json

DB_FILE = "neural_sync.db"
SCHEMA_FILE = os.path.join(os.path.dirname(__file__), "../db/schema.sql")

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Checks for neural_sync.db and creates tables if missing. Also handles simple migrations."""
    if not os.path.exists(SCHEMA_FILE):
         raise FileNotFoundError(f"Schema file not found at {SCHEMA_FILE}")

    conn = get_db_connection()

    # Enable creating tables from schema if DB is fresh
    with open(SCHEMA_FILE, "r") as f:
        schema = f.read()
    conn.executescript(schema)

    # Migration Check: Check if new columns exist
    cursor = conn.cursor()
    cursor.execute("PRAGMA table_info(action_items)")
    columns = [row['name'] for row in cursor.fetchall()]

    if 'tags' not in columns:
        print("Migrating DB: Adding 'tags' to action_items")
        cursor.execute("ALTER TABLE action_items ADD COLUMN tags TEXT")

    if 'project' not in columns:
        print("Migrating DB: Adding 'project' to action_items")
        cursor.execute("ALTER TABLE action_items ADD COLUMN project TEXT")

    if 'assignee' not in columns:
        print("Migrating DB: Adding 'assignee' to action_items")
        cursor.execute("ALTER TABLE action_items ADD COLUMN assignee TEXT")

    # Check meetings table for project
    cursor.execute("PRAGMA table_info(meetings)")
    m_columns = [row['name'] for row in cursor.fetchall()]
    if 'project' not in m_columns:
        print("Migrating DB: Adding 'project' to meetings")
        # Let's add 'project' to meetings as a primary classification, defaulting to 'General'.
        cursor.execute("ALTER TABLE meetings ADD COLUMN project TEXT DEFAULT 'General'")

    conn.commit()
    conn.close()

def save_meeting(date, title, summary_md, raw_transcript, new_actions, resolved_ids=None, project="General"):
    """
    Saves a meeting and its new action items.
    Also updates status of resolved action items.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Insert meeting
        cursor.execute(
            "INSERT INTO meetings (date, title, summary_md, raw_transcript, project) VALUES (?, ?, ?, ?, ?)",
            (date, title, summary_md, raw_transcript, project)
        )
        meeting_id = cursor.lastrowid

        # Insert new action items
        if new_actions:
            for action in new_actions:
                # Handle list of tags -> json string
                tags = action.get('tags', [])
                if isinstance(tags, list):
                    tags_str = json.dumps(tags)
                else:
                    tags_str = str(tags)

                cursor.execute(
                    """INSERT INTO action_items
                       (meeting_id, task_desc, owner, due_date, status, tags, project, assignee)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        meeting_id,
                        action.get('task'),
                        action.get('owner'),
                        action.get('due_date'),
                        'New',
                        tags_str,
                        action.get('project', 'General'),
                        action.get('assignee', 'Unassigned')
                    )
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

def get_open_actions(filters=None):
    """
    Returns action items with status != 'Completed'.
    Optional filters dict: {'project': '...', 'assignee': '...', 'tag': '...'}
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM action_items WHERE status != 'Completed'"
    params = []

    if filters:
        if filters.get('project'):
            query += " AND project = ?"
            params.append(filters['project'])
        if filters.get('assignee'):
            query += " AND assignee = ?"
            params.append(filters['assignee'])
        if filters.get('tag'):
            # simple substring match for JSON string tags
            query += " AND tags LIKE ?"
            params.append(f"%{filters['tag']}%")

    cursor.execute(query, params)
    actions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return actions

def get_all_actions(filters=None):
    """
    Returns ALL action items (Open and Completed).
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    query = "SELECT * FROM action_items WHERE 1=1"
    params = []

    if filters:
        if filters.get('status'):
            if filters['status'] == 'Open':
                query += " AND status != 'Completed'"
            elif filters['status'] == 'Completed':
                query += " AND status = 'Completed'"

        if filters.get('project'):
            query += " AND project = ?"
            params.append(filters['project'])
        if filters.get('assignee'):
            query += " AND assignee = ?"
            params.append(filters['assignee'])

    cursor.execute(query, params)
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

def get_meetings_by_project(project_name):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM meetings WHERE project = ? ORDER BY date DESC", (project_name,))
    meetings = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return meetings

def get_all_projects():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT project FROM meetings")
    projects = [row['project'] for row in cursor.fetchall() if row['project']]
    # Also fetch projects from action items just in case
    cursor.execute("SELECT DISTINCT project FROM action_items")
    ai_projects = [row['project'] for row in cursor.fetchall() if row['project']]

    all_projects = sorted(list(set(projects + ai_projects)))
    return all_projects

def get_meetings_this_week():
    """Returns the count of meetings this week."""
    conn = get_db_connection()
    cursor = conn.cursor()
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

def update_action_item(action_id, updates):
    """
    Updates arbitrary fields of an action item.
    updates: dict of {column: value}
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    set_clause = ", ".join([f"{key} = ?" for key in updates.keys()])
    values = list(updates.values())
    values.append(action_id)

    cursor.execute(f"UPDATE action_items SET {set_clause} WHERE id = ?", values)
    conn.commit()
    conn.close()
