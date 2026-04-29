"""
Authentication Module

Simple password-based authentication with bcrypt hashing.
"""

import bcrypt
from typing import Optional, Tuple

from .db import get_db


def hash_password(password: str) -> str:
    """
    Hash a password using bcrypt.
    
    Args:
        password: Plain text password
        
    Returns:
        Hashed password string
    """
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')


def verify_password(password: str, password_hash: str) -> bool:
    """
    Verify a password against its hash.
    
    Args:
        password: Plain text password to verify
        password_hash: Stored hash to check against
        
    Returns:
        True if password matches, False otherwise
    """
    try:
        return bcrypt.checkpw(
            password.encode('utf-8'), 
            password_hash.encode('utf-8')
        )
    except Exception:
        return False


def create_user(username: str, password: str) -> Tuple[bool, str]:
    """
    Create a new user account.
    
    Args:
        username: Desired username
        password: Plain text password
        
    Returns:
        Tuple of (success, message)
    """
    # Validate input
    if not username or len(username) < 3:
        return False, "Username must be at least 3 characters"
    
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters"
    
    # Hash password
    password_hash = hash_password(password)
    
    # Create user in database
    db = get_db()
    user_id = db.create_user(username, password_hash)
    
    if user_id:
        return True, f"Account created successfully"
    else:
        return False, "Username already exists"


def authenticate(username: str, password: str) -> Optional[int]:
    """
    Authenticate a user.
    
    Args:
        username: Username to authenticate
        password: Password to verify
        
    Returns:
        User ID if authentication successful, None otherwise
    """
    db = get_db()
    user = db.get_user_by_username(username)
    
    if user and verify_password(password, user['password_hash']):
        return user['id']
    
    return None


def get_user(user_id: int) -> Optional[dict]:
    """
    Get user info by ID.
    
    Args:
        user_id: User ID
        
    Returns:
        User dict (without password_hash) or None
    """
    db = get_db()
    user = db.get_user_by_id(user_id)
    
    if user:
        # Remove sensitive data
        return {
            'id': user['id'],
            'username': user['username'],
            'created_at': user['created_at']
        }
    
    return None
