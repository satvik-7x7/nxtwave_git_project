"""
Database module - SQLite for users, policies, claims, conversations, audit log.
"""

import sqlite3
import json
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any

from config import DB_PATH, ACCOUNT_LOCKOUT_THRESHOLD, ACCOUNT_LOCKOUT_MINUTES


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            failed_login_attempts INTEGER DEFAULT 0,
            locked_until TIMESTAMP,
            last_login_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS policies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            policy_id TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            policy_type TEXT DEFAULT 'general',
            policy_hash TEXT NOT NULL,
            num_clauses INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            claim_id TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            policy_id TEXT,
            claim_type TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'draft',
            incident_date TEXT,
            incident_description TEXT,
            claim_amount REAL,
            location TEXT,
            ai_recommendation TEXT,
            assigned_adjuster_id INTEGER,
            adjuster_decision TEXT,
            adjuster_notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (assigned_adjuster_id) REFERENCES users(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS claim_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            claim_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            actor TEXT NOT NULL,
            actor_id INTEGER,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (claim_id) REFERENCES claims(claim_id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            context_type TEXT NOT NULL,
            context_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            metadata TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS query_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            policy_id TEXT NOT NULL,
            question TEXT NOT NULL,
            decision TEXT NOT NULL,
            validation_verdict TEXT,
            response_time_ms INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Refresh token denylist (for logout / revocation)
    c.execute("""
        CREATE TABLE IF NOT EXISTS revoked_tokens (
            jti TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            revoked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL
        )
    """)

    # Audit log for security-critical events
    c.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            event TEXT NOT NULL,
            details TEXT,
            ip_address TEXT,
            user_agent TEXT,
            success INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Indexes for performance
    c.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_policies_user ON policies(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_claims_user ON claims(user_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_claims_status ON claims(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_claim_events_claim ON claim_events(claim_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_conversations_context ON conversations(user_id, context_type, context_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id, created_at)")

    conn.commit()
    conn.close()


# ============ User Operations ============

def create_user(username: str, email: str, password_hash: str, role: str = "customer") -> Optional[int]:
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?, ?, ?, ?)",
            (username, email, password_hash, role)
        )
        conn.commit()
        return c.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, email, role, last_login_at, created_at FROM users WHERE id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def increment_failed_login(user_id: int) -> int:
    """Increment failed login counter. Lock account if threshold exceeded. Returns new count."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET failed_login_attempts = failed_login_attempts + 1 WHERE id = ?", (user_id,))
    c.execute("SELECT failed_login_attempts FROM users WHERE id = ?", (user_id,))
    count = c.fetchone()["failed_login_attempts"]
    if count >= ACCOUNT_LOCKOUT_THRESHOLD:
        lock_until = datetime.now(timezone.utc) + timedelta(minutes=ACCOUNT_LOCKOUT_MINUTES)
        c.execute("UPDATE users SET locked_until = ? WHERE id = ?",
                  (lock_until.isoformat(), user_id))
    conn.commit()
    conn.close()
    return count


def reset_login_attempts(user_id: int):
    """Reset failed login counter and update last_login."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        UPDATE users
        SET failed_login_attempts = 0, locked_until = NULL, last_login_at = CURRENT_TIMESTAMP
        WHERE id = ?
    """, (user_id,))
    conn.commit()
    conn.close()


def is_account_locked(user: dict) -> bool:
    """Check if account is currently locked."""
    locked_until = user.get("locked_until")
    if not locked_until:
        return False
    try:
        lock_dt = datetime.fromisoformat(locked_until.replace("Z", "+00:00"))
        if lock_dt.tzinfo is None:
            lock_dt = lock_dt.replace(tzinfo=timezone.utc)
        return lock_dt > datetime.now(timezone.utc)
    except (ValueError, AttributeError):
        return False


# ============ Refresh Token Management ============

def revoke_token(jti: str, user_id: int, expires_at: datetime):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT OR IGNORE INTO revoked_tokens (jti, user_id, expires_at)
        VALUES (?, ?, ?)
    """, (jti, user_id, expires_at.isoformat()))
    conn.commit()
    conn.close()


def is_token_revoked(jti: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (jti,))
    exists = c.fetchone() is not None
    conn.close()
    return exists


def cleanup_expired_tokens():
    """Remove expired revoked tokens. Call periodically."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM revoked_tokens WHERE expires_at < ?",
              (datetime.now(timezone.utc).isoformat(),))
    conn.commit()
    conn.close()


# ============ Audit Log ============

def audit(event: str, user_id: int = None, details: dict = None,
          ip_address: str = None, user_agent: str = None, success: bool = True):
    """Log a security-critical event for audit trail."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO audit_log (user_id, event, details, ip_address, user_agent, success)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, event, json.dumps(details) if details else None,
          ip_address, user_agent, 1 if success else 0))
    conn.commit()
    conn.close()


def get_audit_log(user_id: int = None, limit: int = 100) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    if user_id:
        c.execute("""
            SELECT * FROM audit_log WHERE user_id = ?
            ORDER BY created_at DESC LIMIT ?
        """, (user_id, limit))
    else:
        c.execute("SELECT * FROM audit_log ORDER BY created_at DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    results = []
    for r in rows:
        d = dict(r)
        if d.get("details"):
            try:
                d["details"] = json.loads(d["details"])
            except json.JSONDecodeError:
                pass
        results.append(d)
    return results


# ============ Policy Operations ============

def add_policy(policy_id: str, user_id: int, filename: str,
               policy_type: str, policy_hash: str, num_clauses: int = 0) -> bool:
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("""
            INSERT INTO policies (policy_id, user_id, filename, policy_type, policy_hash, num_clauses)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (policy_id, user_id, filename, policy_type, policy_hash, num_clauses))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        c = conn.cursor()
        c.execute("""
            UPDATE policies SET filename=?, policy_type=?, num_clauses=?, created_at=CURRENT_TIMESTAMP
            WHERE policy_id=? AND user_id=?
        """, (filename, policy_type, num_clauses, policy_id, user_id))
        conn.commit()
        return True
    finally:
        conn.close()


def get_user_policies(user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM policies WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_policy(policy_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM policies WHERE policy_id = ?", (policy_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def delete_policy(policy_id: str, user_id: int) -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM policies WHERE policy_id=? AND user_id=?", (policy_id, user_id))
    deleted = c.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


# ============ Claims Operations ============

def create_claim(claim_id: str, user_id: int, claim_type: str,
                 policy_id: str = None, incident_date: str = None,
                 incident_description: str = None, claim_amount: float = None,
                 location: str = None) -> bool:
    conn = get_connection()
    try:
        c = conn.cursor()
        c.execute("""
            INSERT INTO claims (claim_id, user_id, policy_id, claim_type, status,
                               incident_date, incident_description, claim_amount, location)
            VALUES (?, ?, ?, ?, 'submitted', ?, ?, ?, ?)
        """, (claim_id, user_id, policy_id, claim_type, incident_date,
              incident_description, claim_amount, location))
        conn.commit()
        add_claim_event(claim_id, "created", "system", None, "Claim submitted by customer")
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_claim(claim_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM claims WHERE claim_id = ?", (claim_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_claims(user_id: int) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM claims WHERE user_id = ? ORDER BY created_at DESC", (user_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_claims_queue(status: str = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    if status:
        c.execute("""
            SELECT c.*, u.username as customer_name
            FROM claims c JOIN users u ON c.user_id = u.id
            WHERE c.status = ? ORDER BY c.created_at ASC
        """, (status,))
    else:
        c.execute("""
            SELECT c.*, u.username as customer_name
            FROM claims c JOIN users u ON c.user_id = u.id
            WHERE c.status IN ('submitted', 'under_review')
            ORDER BY c.created_at ASC
        """)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_claim_status(claim_id: str, status: str, **kwargs) -> bool:
    conn = get_connection()
    c = conn.cursor()
    sets = ["status=?", "updated_at=CURRENT_TIMESTAMP"]
    vals = [status]
    for k, v in kwargs.items():
        if k in ("ai_recommendation", "assigned_adjuster_id", "adjuster_decision", "adjuster_notes"):
            sets.append(f"{k}=?")
            vals.append(v)
    vals.append(claim_id)
    c.execute(f"UPDATE claims SET {', '.join(sets)} WHERE claim_id=?", vals)
    updated = c.rowcount > 0
    conn.commit()
    conn.close()
    return updated


def add_claim_event(claim_id: str, event_type: str, actor: str,
                    actor_id: int = None, details: str = None):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO claim_events (claim_id, event_type, actor, actor_id, details)
        VALUES (?, ?, ?, ?, ?)
    """, (claim_id, event_type, actor, actor_id, details))
    conn.commit()
    conn.close()


def get_claim_events(claim_id: str) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM claim_events WHERE claim_id=? ORDER BY created_at ASC", (claim_id,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============ Conversations ============

def add_message(user_id: int, context_type: str, context_id: str,
                role: str, content: str, metadata: dict = None):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO conversations (user_id, context_type, context_id, role, content, metadata)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, context_type, context_id, role, content,
          json.dumps(metadata) if metadata else None))
    conn.commit()
    conn.close()


def get_conversation(user_id: int, context_type: str, context_id: str,
                     limit: int = 50) -> List[Dict[str, Any]]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT * FROM conversations
        WHERE user_id=? AND context_type=? AND context_id=?
        ORDER BY created_at ASC LIMIT ?
    """, (user_id, context_type, context_id, limit))
    rows = c.fetchall()
    conn.close()
    results = []
    for r in rows:
        d = dict(r)
        if d.get("metadata"):
            d["metadata"] = json.loads(d["metadata"])
        results.append(d)
    return results


# ============ Query Logging ============

def log_query(user_id: int, policy_id: str, question: str,
              decision: str, validation_verdict: str = None,
              response_time_ms: int = None):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO query_log (user_id, policy_id, question, decision, validation_verdict, response_time_ms)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (user_id, policy_id, question, decision, validation_verdict, response_time_ms))
    conn.commit()
    conn.close()


def get_adjuster_stats() -> Dict[str, Any]:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as total FROM claims")
    total = c.fetchone()["total"]
    c.execute("SELECT status, COUNT(*) as count FROM claims GROUP BY status")
    by_status = {r["status"]: r["count"] for r in c.fetchall()}
    c.execute("SELECT claim_type, COUNT(*) as count FROM claims GROUP BY claim_type")
    by_type = {r["claim_type"]: r["count"] for r in c.fetchall()}
    conn.close()
    return {"total_claims": total, "by_status": by_status, "by_type": by_type}


# Initialize on import
init_db()
