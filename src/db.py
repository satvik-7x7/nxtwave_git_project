"""
Database Module

SQLite database for users, policies, and query logs.
Uses HF Spaces persistent storage when available.
"""

import sqlite3
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any


def get_persistent_path(subpath: str = "") -> str:
    """Get path that persists on HF Spaces."""
    # HF Spaces provides persistent storage at /data
    if os.path.exists("/data"):
        base = "/data"
    else:
        base = "data"
    
    full_path = os.path.join(base, subpath)
    os.makedirs(os.path.dirname(full_path) if subpath else full_path, exist_ok=True)
    return full_path


class Database:
    """SQLite database manager for persistence."""
    
    def __init__(self, db_path: str = None):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path or get_persistent_path("app.db")
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        # Initialize database
        self._init_db()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _init_db(self):
        """Initialize database tables."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # Users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Policies table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS policies (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                num_clauses INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        ''')
        
        # Query logs table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS queries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                policy_id TEXT NOT NULL,
                question TEXT NOT NULL,
                decision TEXT NOT NULL,
                reason TEXT,
                citations TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id),
                FOREIGN KEY (policy_id) REFERENCES policies(id)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    # ============ User Methods ============
    
    def create_user(self, username: str, password_hash: str) -> Optional[int]:
        """
        Create a new user.
        
        Returns:
            User ID if successful, None if username exists
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                'INSERT INTO users (username, password_hash) VALUES (?, ?)',
                (username, password_hash)
            )
            conn.commit()
            user_id = cursor.lastrowid
            conn.close()
            return user_id
        except sqlite3.IntegrityError:
            conn.close()
            return None
    
    def get_user_by_username(self, username: str) -> Optional[Dict]:
        """Get user by username."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict]:
        """Get user by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
    
    # ============ Policy Methods ============
    
    def create_policy(self, policy_id: str, user_id: int, filename: str, 
                     num_clauses: int = 0) -> bool:
        """Create a new policy record."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute(
                '''INSERT INTO policies (id, user_id, filename, num_clauses) 
                   VALUES (?, ?, ?, ?)''',
                (policy_id, user_id, filename, num_clauses)
            )
            conn.commit()
            conn.close()
            return True
        except sqlite3.IntegrityError:
            conn.close()
            return False
    
    def get_policies_by_user(self, user_id: int) -> List[Dict]:
        """Get all policies for a user."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'SELECT * FROM policies WHERE user_id = ? ORDER BY created_at DESC',
            (user_id,)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_policy(self, policy_id: str) -> Optional[Dict]:
        """Get a policy by ID."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM policies WHERE id = ?', (policy_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return dict(row)
        return None
    
    def delete_policy(self, policy_id: str, user_id: int) -> bool:
        """Delete a policy (only if owned by user)."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'DELETE FROM policies WHERE id = ? AND user_id = ?',
            (policy_id, user_id)
        )
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        
        return deleted
    
    # ============ Query Log Methods ============
    
    def log_query(self, user_id: int, policy_id: str, question: str,
                  decision: str, reason: str = None, citations: List[str] = None):
        """Log a query for audit trail."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        citations_str = ','.join(citations) if citations else ''
        
        cursor.execute(
            '''INSERT INTO queries 
               (user_id, policy_id, question, decision, reason, citations)
               VALUES (?, ?, ?, ?, ?, ?)''',
            (user_id, policy_id, question, decision, reason, citations_str)
        )
        conn.commit()
        conn.close()
    
    def get_queries_by_user(self, user_id: int, limit: int = 50) -> List[Dict]:
        """Get recent queries for a user."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            '''SELECT q.*, p.filename as policy_name 
               FROM queries q 
               JOIN policies p ON q.policy_id = p.id
               WHERE q.user_id = ? 
               ORDER BY q.timestamp DESC LIMIT ?''',
            (user_id, limit)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_queries_by_policy(self, policy_id: str, limit: int = 50) -> List[Dict]:
        """Get recent queries for a policy."""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute(
            'SELECT * FROM queries WHERE policy_id = ? ORDER BY timestamp DESC LIMIT ?',
            (policy_id, limit)
        )
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]


# Global database instance
_db_instance = None

def get_db() -> Database:
    """Get the global database instance."""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance
