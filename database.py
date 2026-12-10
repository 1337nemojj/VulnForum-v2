# database.py
import sqlite3
import os
from pathlib import Path

DB_NAME = os.environ.get("DATABASE_PATH", "vulnfirm.db")

def create_db():
    # Container data lives in a named volume; native runs keep the old path.
    Path(DB_NAME).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_NAME)
    try:
        _initialize(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _initialize(conn):
    # Serialize first-run initialization and never erase existing lab progress.
    conn.execute("BEGIN IMMEDIATE")
    c = conn.cursor()
    new_users = c.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'"
    ).fetchone() is None
    new_messages = c.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='messages'"
    ).fetchone() is None
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Тестовые пользователи
    users = [
        ('admin', 'admin123', 'admin'),
        ('user1', 'pass123', 'user'),
        ('qwer', 'qwer', 'user')
    ]
    
    if new_users:
        c.executemany("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", users)
    
    # Create messages table
    c.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    
    # Optional: sample messages
    sample_msgs = [
        (1, 'Welcome to the vulnerable forum!'),
        (2, 'Hello from user1'),
        (3, 'This is a test message')
    ]
    if new_users and new_messages:
        c.executemany("INSERT INTO messages (user_id, content) VALUES (?, ?)", sample_msgs)

if __name__ == "__main__":
    create_db()
    print(f"База {DB_NAME} готова; существующие данные сохранены.")
