"""
Storage Module

File storage for policies and chunks with user isolation.
Uses HF Spaces persistent storage when available.
"""

import os
import json
import shutil
from pathlib import Path
from typing import Optional, List, Dict

from .pdf_processor import Clause
from .db import get_persistent_path


class Storage:
    """File storage manager with user isolation."""
    
    def __init__(self, base_path: str = None):
        """
        Initialize storage.
        
        Args:
            base_path: Base directory for all storage
        """
        # Use HF Spaces persistent storage if available
        if base_path:
            self.base_path = Path(base_path)
        else:
            self.base_path = Path(get_persistent_path(""))
        
        self.policies_path = self.base_path / "policies"
        self.chunks_path = self.base_path / "chunks"
        
        # Ensure directories exist
        self.policies_path.mkdir(parents=True, exist_ok=True)
        self.chunks_path.mkdir(parents=True, exist_ok=True)
    
    def _get_user_policy_dir(self, user_id: int) -> Path:
        """Get user's policy directory."""
        path = self.policies_path / str(user_id)
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    def _get_user_chunks_dir(self, user_id: int) -> Path:
        """Get user's chunks directory."""
        path = self.chunks_path / str(user_id)
        path.mkdir(parents=True, exist_ok=True)
        return path
    
    # ============ Policy PDF Storage ============
    
    def save_policy_pdf(self, user_id: int, policy_id: str, 
                       pdf_bytes: bytes) -> str:
        """
        Save a policy PDF file.
        
        Args:
            user_id: Owner's user ID
            policy_id: Policy identifier
            pdf_bytes: PDF file content
            
        Returns:
            Path to saved file
        """
        user_dir = self._get_user_policy_dir(user_id)
        file_path = user_dir / f"{policy_id}.pdf"
        
        with open(file_path, 'wb') as f:
            f.write(pdf_bytes)
        
        return str(file_path)
    
    def get_policy_pdf(self, user_id: int, policy_id: str) -> Optional[bytes]:
        """
        Get a policy PDF file.
        
        Args:
            user_id: Owner's user ID (for isolation)
            policy_id: Policy identifier
            
        Returns:
            PDF bytes or None if not found
        """
        file_path = self._get_user_policy_dir(user_id) / f"{policy_id}.pdf"
        
        if file_path.exists():
            with open(file_path, 'rb') as f:
                return f.read()
        return None
    
    def delete_policy_pdf(self, user_id: int, policy_id: str) -> bool:
        """Delete a policy PDF file."""
        file_path = self._get_user_policy_dir(user_id) / f"{policy_id}.pdf"
        
        if file_path.exists():
            file_path.unlink()
            return True
        return False
    
    # ============ Chunks Storage ============
    
    def save_chunks(self, user_id: int, policy_id: str, 
                   clauses: List[Clause]) -> str:
        """
        Save policy clauses as JSON.
        
        Args:
            user_id: Owner's user ID
            policy_id: Policy identifier
            clauses: List of Clause objects
            
        Returns:
            Path to saved file
        """
        user_dir = self._get_user_chunks_dir(user_id)
        file_path = user_dir / f"{policy_id}.json"
        
        # Convert clauses to dicts
        chunks_data = [clause.to_dict() for clause in clauses]
        
        with open(file_path, 'w') as f:
            json.dump(chunks_data, f, indent=2)
        
        return str(file_path)
    
    def get_chunks(self, user_id: int, policy_id: str) -> Optional[List[Dict]]:
        """
        Get policy clauses from JSON.
        
        Args:
            user_id: Owner's user ID
            policy_id: Policy identifier
            
        Returns:
            List of clause dicts or None if not found
        """
        file_path = self._get_user_chunks_dir(user_id) / f"{policy_id}.json"
        
        if file_path.exists():
            with open(file_path, 'r') as f:
                return json.load(f)
        return None
    
    def delete_chunks(self, user_id: int, policy_id: str) -> bool:
        """Delete chunks JSON file."""
        file_path = self._get_user_chunks_dir(user_id) / f"{policy_id}.json"
        
        if file_path.exists():
            file_path.unlink()
            return True
        return False
    
    # ============ Cleanup ============
    
    def delete_all_user_data(self, user_id: int, policy_id: str) -> bool:
        """Delete all data for a policy."""
        pdf_deleted = self.delete_policy_pdf(user_id, policy_id)
        chunks_deleted = self.delete_chunks(user_id, policy_id)
        return pdf_deleted or chunks_deleted


# Global storage instance
_storage_instance = None

def get_storage() -> Storage:
    """Get the global storage instance."""
    global _storage_instance
    if _storage_instance is None:
        _storage_instance = Storage()
    return _storage_instance
