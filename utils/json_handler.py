import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, List, Dict, Optional
import threading
import logging

logger = logging.getLogger(__name__)

class JSONHandler:
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.lock = threading.Lock()
        self.ensure_file_exists()
    
    def ensure_file_exists(self):
        """Create file with empty array if it doesn't exist"""
        if not self.filepath.exists():
            self.filepath.parent.mkdir(parents=True, exist_ok=True)
            with self.lock:
                with open(self.filepath, 'w', encoding='utf-8') as f:
                    json.dump([], f, ensure_ascii=False, indent=2)
    
    def read(self) -> List[Dict[str, Any]]:
        """Read data from JSON file"""
        try:
            with self.lock:
                with open(self.filepath, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if not content:
                        return []
                    return json.loads(content)
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error in {self.filepath}: {e}")
            # Backup corrupted file
            self.backup_corrupted_file()
            return []
        except FileNotFoundError:
            self.ensure_file_exists()
            return []
        except Exception as e:
            logger.error(f"Error reading {self.filepath}: {e}")
            return []
    
    def write(self, data: List[Dict[str, Any]]) -> bool:
        """Atomic write to JSON file"""
        try:
            # Create temporary file
            temp_dir = self.filepath.parent
            with tempfile.NamedTemporaryFile(
                mode='w',
                dir=temp_dir,
                suffix='.tmp',
                delete=False,
                encoding='utf-8'
            ) as temp_file:
                json.dump(data, temp_file, ensure_ascii=False, indent=2)
                temp_file.flush()
                os.fsync(temp_file.fileno())
                temp_path = temp_file.name
            
            # Atomic replace
            with self.lock:
                backup_path = self.filepath.with_suffix('.json.bak')
                
                # Backup existing file
                if self.filepath.exists():
                    os.replace(self.filepath, backup_path)
                
                # Move temp file to target
                os.replace(temp_path, self.filepath)
                
                # Remove backup if everything succeeded
                if backup_path.exists():
                    os.remove(backup_path)
            
            return True
        except Exception as e:
            logger.error(f"Error writing to {self.filepath}: {e}")
            # Try to restore from backup
            self.restore_from_backup()
            return False
    
    def append(self, item: Dict[str, Any]) -> bool:
        """Append item to array"""
        data = self.read()
        data.append(item)
        return self.write(data)
    
    def update(self, item_id: str, update_data: Dict[str, Any]) -> bool:
        """Update item by ID"""
        data = self.read()
        for i, item in enumerate(data):
            if item.get('id') == item_id:
                data[i].update(update_data)
                data[i]['updated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S')
                return self.write(data)
        return False
    
    def delete(self, item_id: str) -> bool:
        """Delete item by ID"""
        data = self.read()
        initial_len = len(data)
        data = [item for item in data if item.get('id') != item_id]
        if len(data) < initial_len:
            return self.write(data)
        return False
    
    def find(self, key: str, value: Any) -> Optional[Dict[str, Any]]:
        """Find item by key-value pair"""
        data = self.read()
        for item in data:
            if item.get(key) == value:
                return item
        return None
    
    def find_all(self, key: str, value: Any) -> List[Dict[str, Any]]:
        """Find all items matching key-value pair"""
        data = self.read()
        return [item for item in data if item.get(key) == value]
    
    def backup_corrupted_file(self):
        """Create backup of corrupted file"""
        try:
            if self.filepath.exists():
                timestamp = time.strftime('%Y%m%d_%H%M%S')
                backup_path = self.filepath.with_suffix(f'.corrupted.{timestamp}.json')
                os.replace(self.filepath, backup_path)
                logger.warning(f"Backed up corrupted file to {backup_path}")
        except Exception as e:
            logger.error(f"Error backing up corrupted file: {e}")
    
    def restore_from_backup(self):
        """Restore from backup file if exists"""
        try:
            backup_path = self.filepath.with_suffix('.json.bak')
            if backup_path.exists():
                os.replace(backup_path, self.filepath)
                logger.info(f"Restored from backup: {backup_path}")
                return True
        except Exception as e:
            logger.error(f"Error restoring from backup: {e}")
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get file statistics"""
        try:
            data = self.read()
            return {
                'file_size': self.filepath.stat().st_size if self.filepath.exists() else 0,
                'item_count': len(data),
                'last_modified': time.ctime(self.filepath.stat().st_mtime) if self.filepath.exists() else None,
                'file_path': str(self.filepath)
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            return {}
