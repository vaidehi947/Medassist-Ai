"""
database.py
SQLite Database management for MedAssist AI.
Handles connection, initialization, schemas, and CRUD operations.
"""

import sqlite3
import os
import logging
from datetime import datetime
import config

logger = logging.getLogger(__name__)

def get_connection():
    """Returns a thread-safe connection to the SQLite database."""
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    # Enable foreign keys
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    """Initializes the database tables and default admin user if not exists."""
    # Ensure directory exists (handled in config, but double check)
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    
    conn = get_connection()
    cursor = conn.cursor()
    
    # 1. Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'user' NOT NULL, -- 'user' or 'admin'
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    
    # 2. Chats Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS chats (
        id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)
    
    # 3. Messages Table (Stores chat content and feedback)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id TEXT NOT NULL,
        role TEXT NOT NULL, -- 'user' or 'assistant'
        content TEXT NOT NULL,
        feedback INTEGER DEFAULT 0, -- 0 = neutral, 1 = liked, -1 = disliked
        rating_comment TEXT,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
    );
    """)
    
    # 4. Uploaded Files Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS uploaded_files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat_id TEXT NOT NULL,
        filename TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_type TEXT NOT NULL, -- 'pdf', 'docx', 'txt', 'prescription_img', 'blood_report_img'
        uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(chat_id) REFERENCES chats(id) ON DELETE CASCADE
    );
    """)
    
    # 5. Queries Log for Analytics (Tracks search history for "most asked questions")
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS analytics_queries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        query_text TEXT NOT NULL,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL
    );
    """)
    
    conn.commit()
    conn.close()
    logger.info("Database initialized successfully.")

# --- USER OPERATIONS ---

def create_user(username, password_hash, role='user'):
    """Inserts a new user into the database."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (username, password_hash, role)
        )
        conn.commit()
        user_id = cursor.lastrowid
        return user_id
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()

def get_user_by_username(username):
    """Retrieves a user by username."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()
    return user

def get_user_by_id(user_id):
    """Retrieves a user by ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

# --- CHAT OPERATIONS ---

def create_chat(chat_id, user_id, title):
    """Creates a new chat session."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO chats (id, user_id, title) VALUES (?, ?, ?)",
            (chat_id, user_id, title)
        )
        conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error creating chat: {e}")
        return False
    finally:
        conn.close()

def get_user_chats(user_id):
    """Retrieves all chats for a specific user, sorted by update time."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM chats WHERE user_id = ? ORDER BY updated_at DESC",
        (user_id,)
    )
    chats = cursor.fetchall()
    conn.close()
    return chats

def delete_chat(chat_id):
    """Deletes a chat session and all cascading records (messages, files)."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
        conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error deleting chat {chat_id}: {e}")
        return False
    finally:
        conn.close()

def update_chat_title(chat_id, new_title):
    """Updates the title of a chat."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE chats SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (new_title, chat_id)
        )
        conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error updating chat title: {e}")
        return False
    finally:
        conn.close()

# --- MESSAGE OPERATIONS ---

def add_message(chat_id, role, content):
    """Adds a chat message to the history and updates the chat timestamp."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, role, content)
        )
        cursor.execute(
            "UPDATE chats SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (chat_id,)
        )
        conn.commit()
        return cursor.lastrowid
    except Exception as e:
        logger.error(f"Error adding message: {e}")
        return None
    finally:
        conn.close()

def get_chat_messages(chat_id):
    """Retrieves all messages for a specific chat."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM messages WHERE chat_id = ? ORDER BY timestamp ASC",
        (chat_id,)
    )
    messages = cursor.fetchall()
    conn.close()
    return messages

def update_message_feedback(message_id, feedback_value, rating_comment=None):
    """Updates feedback value (1 = like, -1 = dislike) and comment for a message."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE messages SET feedback = ?, rating_comment = ? WHERE id = ?",
            (feedback_value, rating_comment, message_id)
        )
        conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error updating feedback: {e}")
        return False
    finally:
        conn.close()

# --- FILE OPERATIONS ---

def log_uploaded_file(chat_id, filename, file_path, file_type):
    """Registers an uploaded file in the database."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO uploaded_files (chat_id, filename, file_path, file_type) VALUES (?, ?, ?, ?)",
            (chat_id, filename, file_path, file_type)
        )
        conn.commit()
        return cursor.lastrowid
    except Exception as e:
        logger.error(f"Error logging uploaded file: {e}")
        return None
    finally:
        conn.close()

def get_chat_uploaded_files(chat_id):
    """Retrieves all files uploaded within a specific chat."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM uploaded_files WHERE chat_id = ? ORDER BY uploaded_at ASC",
        (chat_id,)
    )
    files = cursor.fetchall()
    conn.close()
    return files

# --- ANALYTICS & LOGGING ---

def log_search_query(user_id, query_text):
    """Logs a query text for analytics purposes."""
    if not query_text or len(query_text.strip()) < 3:
        return
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO analytics_queries (user_id, query_text) VALUES (?, ?)",
            (user_id, query_text.strip())
        )
        conn.commit()
    except Exception as e:
        logger.error(f"Error logging search query: {e}")
    finally:
        conn.close()

def get_admin_analytics():
    """Gathers usage statistics for the Admin Panel."""
    conn = get_connection()
    cursor = conn.cursor()
    analytics = {}
    
    try:
        # Total Users
        cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'user'")
        analytics['total_users'] = cursor.fetchone()[0]
        
        # Total Admin Users
        cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'")
        analytics['total_admins'] = cursor.fetchone()[0]
        
        # Total Chats
        cursor.execute("SELECT COUNT(*) FROM chats")
        analytics['total_chats'] = cursor.fetchone()[0]
        
        # Total Messages
        cursor.execute("SELECT COUNT(*) FROM messages")
        analytics['total_messages'] = cursor.fetchone()[0]
        
        # Total Uploaded Files
        cursor.execute("SELECT COUNT(*) FROM uploaded_files")
        analytics['total_uploaded_files'] = cursor.fetchone()[0]
        
        # Feedback details (Likes & Dislikes)
        cursor.execute("SELECT COUNT(*) FROM messages WHERE feedback = 1")
        analytics['total_likes'] = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM messages WHERE feedback = -1")
        analytics['total_dislikes'] = cursor.fetchone()[0]
        
        # Get all feedback entries with comments and messages
        cursor.execute("""
            SELECT m.id, m.chat_id, m.content, m.feedback, m.rating_comment, m.timestamp, u.username 
            FROM messages m 
            JOIN chats c ON m.chat_id = c.id
            JOIN users u ON c.user_id = u.id
            WHERE m.feedback != 0 
            ORDER BY m.timestamp DESC
        """)
        analytics['recent_feedback'] = [dict(row) for row in cursor.fetchall()]
        
        # Most active users
        cursor.execute("""
            SELECT u.username, COUNT(c.id) as chat_count 
            FROM users u 
            LEFT JOIN chats c ON u.id = c.user_id 
            WHERE u.role = 'user'
            GROUP BY u.id 
            ORDER BY chat_count DESC 
            LIMIT 5
        """)
        analytics['top_users'] = [dict(row) for row in cursor.fetchall()]
        
        # Uploaded files list for admin overview
        cursor.execute("""
            SELECT f.filename, f.file_type, f.uploaded_at, c.id as chat_id, u.username
            FROM uploaded_files f
            JOIN chats c ON f.chat_id = c.id
            JOIN users u ON c.user_id = u.id
            ORDER BY f.uploaded_at DESC
            LIMIT 10
        """)
        analytics['recent_uploads'] = [dict(row) for row in cursor.fetchall()]
        
        # Most Common Medical Queries (simple frequency search in logged queries)
        cursor.execute("""
            SELECT query_text, COUNT(*) as query_count 
            FROM analytics_queries 
            GROUP BY LOWER(query_text) 
            ORDER BY query_count DESC 
            LIMIT 10
        """)
        analytics['most_asked_questions'] = [dict(row) for row in cursor.fetchall()]
        
    except Exception as e:
        logger.error(f"Error fetching admin analytics: {e}")
    finally:
        conn.close()
        
    return analytics

# Initialize Database on import
init_db()
