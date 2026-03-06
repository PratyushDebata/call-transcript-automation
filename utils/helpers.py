"""
Helper utilities for file I/O, logging, and data processing.
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
import logging

# Configure logging
def setup_logging(name: str) -> logging.Logger:
    """Setup logging for a module."""
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    
    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG)
    
    # Format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    ch.setFormatter(formatter)
    
    if not logger.handlers:
        logger.addHandler(ch)
    
    return logger

def load_transcript(filepath: str) -> str:
    """Load a transcript file and return its contents."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        raise FileNotFoundError(f"Transcript file not found: {filepath}")
    except Exception as e:
        raise Exception(f"Error loading transcript: {e}")

def save_json(data: Dict[str, Any], filepath: str, create_dirs: bool = True) -> None:
    """Save JSON data to a file."""
    if create_dirs:
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_json(filepath: str) -> Dict[str, Any]:
    """Load JSON data from a file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError:
        raise ValueError(f"Invalid JSON in file: {filepath}")

def save_markdown(content: str, filepath: str, create_dirs: bool = True) -> None:
    """Save markdown content to a file."""
    if create_dirs:
        Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

def generate_account_id(company_name: str) -> str:
    """Generate account ID from company name."""
    # Convert to lowercase, replace spaces with underscores, remove special chars
    account_id = company_name.lower().strip()
    account_id = account_id.replace(' ', '_')
    account_id = ''.join(c for c in account_id if c.isalnum() or c == '_')
    return account_id

def get_account_folder(base_output_dir: str, account_id: str) -> str:
    """Get the account folder path.

    If the base_output_dir already ends with "accounts", avoid adding it twice.
    """
    base = base_output_dir
    if os.path.basename(base).lower() == "accounts":
        return os.path.join(base, account_id)
    return os.path.join(base, "accounts", account_id)

def get_version_folder(account_folder: str, version: str) -> str:
    """Get the version folder path."""
    return os.path.join(account_folder, version)

def version_exists(account_folder: str, version: str) -> bool:
    """Check if a version already exists."""
    version_folder = get_version_folder(account_folder, version)
    return os.path.exists(version_folder)

def extract_keywords(text: str, keywords: list) -> list:
    """
    Extract keywords from text.
    Case-insensitive matching.
    """
    results = []
    text_lower = text.lower()
    
    for keyword in keywords:
        if keyword.lower() in text_lower:
            results.append(keyword)
    
    return results

def extract_between_markers(text: str, start_marker: str, end_marker: str) -> Optional[str]:
    """Extract text between two markers."""
    start_idx = text.find(start_marker)
    if start_idx == -1:
        return None
    
    start_idx += len(start_marker)
    end_idx = text.find(end_marker, start_idx)
    
    if end_idx == -1:
        return None
    
    return text[start_idx:end_idx].strip()

def extract_lines_with_keyword(text: str, keyword: str) -> list:
    """Extract all lines containing a keyword."""
    lines = text.split('\n')
    matching_lines = [
        line.strip() for line in lines 
        if keyword.lower() in line.lower() and line.strip()
    ]
    return matching_lines

def get_timestamp() -> str:
    """Get current ISO timestamp."""
    return datetime.utcnow().isoformat()

def compare_dicts(old: Dict, new: Dict) -> Dict[str, Any]:
    """
    Compare two dictionaries and return changes.
    Returns dict with 'added', 'removed', and 'modified' keys.
    """
    changes = {
        "added": {},
        "removed": {},
        "modified": {}
    }
    
    # Check modified and added
    for key, new_value in new.items():
        if key not in old:
            changes["added"][key] = new_value
        elif old[key] != new_value:
            changes["modified"][key] = {
                "old": old[key],
                "new": new_value
            }
    
    # Check removed
    for key, old_value in old.items():
        if key not in new:
            changes["removed"][key] = old_value
    
    return changes

def flatten_dict(d: Dict, parent_key: str = '', sep: str = '.') -> Dict:
    """Flatten nested dictionary."""
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

def list_transcripts(directory: str) -> list:
    """List all transcript files in a directory."""
    if not os.path.exists(directory):
        return []
    
    transcripts = []
    for file in os.listdir(directory):
        if file.endswith(".txt"):
            transcripts.append(os.path.join(directory, file))
    
    return sorted(transcripts)

def extract_company_name_from_filename(filename: str) -> str:
    """Extract company name from filename."""
    # Remove .txt extension
    name = filename.replace('.txt', '')
    # Remove _demo or _onboarding suffix
    name = name.replace('_demo', '').replace('_onboarding', '')
    # Replace underscores with spaces for display
    display_name = name.replace('_', ' ')
    return display_name

def is_onboarding_file(filename: str) -> bool:
    """Check if a file is an onboarding call transcript."""
    return 'onboarding' in filename.lower()

def is_demo_file(filename: str) -> bool:
    """Check if a file is a demo call transcript."""
    return 'demo' in filename.lower()
