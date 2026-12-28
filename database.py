from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent / "blend_users.db"

VALID_ROLES = ("user", "assistant")


def get_connection(db_path=None):
    path = db_path if db_path is not None else DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database(db_path=None):
    conn = get_connection(db_path)
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT 'New conversation',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('user','assistant')),
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_conv_user ON conversations(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conversation_id)")
        conn.commit()
    finally:
        conn.close()


def _committed(conn, func):
    try:
        result = func(conn)
        conn.commit()
        return result
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_conversation(user_id, title="New conversation", db_path=None):
    conn = get_connection(db_path)
    return _committed(
        conn,
        lambda c: c.execute(
            "INSERT INTO conversations (user_id, title) VALUES (?, ?)",
            (user_id, title),
        ).lastrowid,
    )


def list_conversations(user_id, db_path=None):
    conn = get_connection(db_path)
    return _committed(
        conn,
        lambda c: [
            dict(r)
            for r in c.execute(
                "SELECT id, user_id, title, created_at, updated_at FROM conversations WHERE user_id=? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        ],
    )


def load_messages(conversation_id, user_id, db_path=None):
    conn = get_connection(db_path)
    return _committed(
        conn,
        lambda c: _messages_for(c, conversation_id, user_id),
    )


def _messages_for(conn, conversation_id, user_id):
    conv = conn.execute(
        "SELECT id FROM conversations WHERE id=? AND user_id=?",
        (conversation_id, user_id),
    ).fetchone()
    if conv is None:
        return None
    return [
        dict(r)
        for r in c_execute_messages(conn, conversation_id)
    ]


def c_execute_messages(conn, conversation_id):
    return conn.execute(
        "SELECT id, role, content, created_at FROM messages WHERE conversation_id=? ORDER BY id ASC",
        (conversation_id,),
    ).fetchall()


def save_message(conversation_id, role, content, user_id, db_path=None):
    if role not in VALID_ROLES:
        raise ValueError("Invalid role")
    conn = get_connection(db_path)
    return _committed(
        conn,
        lambda c: _save_message_within(c, conversation_id, role, content, user_id),
    )


def _save_message_within(conn, conversation_id, role, content, user_id):
    conv = conn.execute(
        "SELECT id FROM conversations WHERE id=? AND user_id=?",
        (conversation_id, user_id),
    ).fetchone()
    if conv is None:
        raise PermissionError("Not authorized")
    cur = conn.execute(
        "INSERT INTO messages (conversation_id, role, content) VALUES (?,?,?)",
        (conversation_id, role, content),
    )
    conn.execute(
        "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (conversation_id,),
    )
    return cur.lastrowid


def delete_conversation(conversation_id, user_id, db_path=None):
    conn = get_connection(db_path)
    return _committed(
        conn,
        lambda c: c.execute(
            "DELETE FROM conversations WHERE id=? AND user_id=?",
            (conversation_id, user_id),
        ).rowcount
        > 0,
    )


def update_conversation_title(conversation_id, user_id, title, db_path=None):
    title = (title or "").strip()[:200]
    if not title:
        return False
    conn = get_connection(db_path)
    return _committed(
        conn,
        lambda c: c.execute(
            "UPDATE conversations SET title=? WHERE id=? AND user_id=? AND title='New conversation'",
            (title, conversation_id, user_id),
        ).rowcount
        > 0,
    )
