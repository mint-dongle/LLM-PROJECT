import sqlite3
import os
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE_DIR,"chat_history.db")

def get_connection():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def create_table():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS conversations(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT 'New Chat',
            created_at TEXT,
            updated_at TEXT
        )

    """)

    c.execute("""
        CREATE TABLE IF NOT EXIST messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            time TEXT,
            FOREIGN KEY(conversation_id)
                REFERENCES conversations(id)
                ON DELETE CASCADE
        )
    """)

    #migrate existing q/a records
    old_table = c.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name='chats'
    """).fetchone()

    if old_table:
        migrated = c.execute(
            "SELECT COUNT(*) FROM messages"
        ).fetchone()[0]

        if migrated == 0:
            old_rows = c.execute("""
                SELECT id, question, answer, time
                FROM chats ORDER BY id ASC
            """).fetchall()

            for row in old_rows:
                chat_time = row['time'] or datetime.now().strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                c.execute("""
                    INSERT INTO conversations(title, created_at, updated_at)
                    VALUES (?,?,?)
                """,(row["question"][:50],chat_time,chat_time))

                conversation_id = c.lastrowid
                c.execute("""
                    INSERT INTO messages
                    (conversion_id, role, content, time)
                    VALUES (?,?,?,?)
                """,(
                    conversation_id, "user",
                    row["question"], chat_time
                ))
                c.execute("""
                    INSERT INTO messages
                    (conversion_id,role,content,time)
                    VALUES (?,?,?,?)
                """,(
                    conversation_id,"assisstant",
                    row["answer"], chat_time 
                ))
    conn.commit()
    conn.close()

def create_conversation(title='New Chat'):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    c = conn.cursor()
    c.execute("""
        INSERT INTO conversations(title, created_at, updated_at)
        VALUES (?,?,?)
    """,(title[:50],now,now))
    conversation_id = c.lastrowid
    conn.commit()
    conn.close()
    return conversation_id

def conversation_exists(conversation_id):
    if not conversation_id:
        return False
    conn = get_connection()
    result = conn.execute(
        "SELECT id conversations WHERE id = ?"
        (conversation_id,)
    ).fetchone()
    conn.close()
    return result is not None 

# save message 
def save_message(conversation_id,role,content):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    c = conn.cursor()
    c.execute("""
        INSERT INTO messages
        (conversation_id, role, content, time)
        VALUES (?,?,?,?)
    """,(conversation_id,role,content,now))

# this helps to display recently active chat in top
    c.execute("""
        UPDATE conversations
        SET updated_at = ?
        WHERE id = ?
    """(now, conversation_id))
    conn.commit()
    conn.close()

# all conversation pannel

def get_conversation():
    conn = get_connection()
    #retrieve all chat
    rows = conn.execute("""
        SELECT c.id, c.title, c.created_at, c.updated_at
        (
            SELECT content FROM messages
            WHERE conversation_id = c.id
            AND role = 'user'
            ORDER BY ASC
            LIMIT 1
        ) As first_question
        FROM conversations c
        ORDER BY c.updated_at DESC, c.id DESC
    """).fetchall()
    conn.close()
    return rows

# get all messages from a conversation
def get_messages(conversation_id):
    conn = get_connection()
    rows = conn.execute("""
        SELECT id, role, content, time
        FROM messages
        WHERE conversation_id = ?
        ORDER BY id ASC
    """,(conversation_id,)).fetchall()
    conn.close()
    return rows

def get_conversation_history(coversation_id, limit=10):
    conn = get_connection()
    rows = conn.execute("""
        SELECT role, content
        FROM messages
        WHERE conversation_id = ?
        ORDER BY id DESC
        LIMIT ?
    """,(coversation_id, limit)).fetchall()
    conn.close()
    rows = list(reversed(rows))

    return "\n".join(
        f"{row['role'].capitalize()} : {row['content']}"
        for row in rows
    )

def delete_chat(conversation_id):
    conn = get_connection()
    conn.execute(
        "DELETE FROM conversations WHERE id = ?",
        (conversation_id,)
    )
    conn.commit()
    conn.close()

def clear_history():
    conn = get_connection()
    conn.execute("DELETE FROM messages")
    conn.execute("DELETE FROM conversations")
    conn.commit()
    conn.close()