"""
Generate changelog markdown from version changes.

Creates human-readable changelog documenting all updates from v1 to v2.
"""

import json
import sys
import os
# fix module import paths
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from typing import Dict, Any, List
from datetime import datetime

from utils.helpers import setup_logging, load_json

logger = setup_logging(__name__)

def format_field_name(field_path: str) -> str:
    """Convert flattened field path to human readable name."""
    # Remove leading account_id, company_name
    field = field_path.split('.')[-1] if '.' in field_path else field_path
    
    # Convert snake_case to Title Case
    return ' '.join(word.capitalize() for word in field.split('_'))

def format_value(value: Any) -> str:
    """Format a value for display in changelog."""
    if isinstance(value, list):
        return ", ".join(str(v) for v in value) if value else "(empty)"
    elif isinstance(value, dict):
        return str(value)
    elif value is None:
        return "(not set)"
    else:
        return str(value)

def generate_changelog_markdown(v1_memo: Dict[str, Any], v2_memo: Dict[str, Any], 
                               changes: Dict[str, Any]) -> str:
    """
    Generate human-readable changelog markdown.
    """
    logger.info("Generating changelog markdown")
    
    changelog = f"""# Account Configuration Changelog

## {v2_memo.get('company_name', 'Unknown Company')} (Account: {v2_memo.get('account_id', 'unknown')})

**Version:** v1 → v2  
**Generated:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}

---

## Summary

This changelog documents all changes made to the account configuration during the onboarding process.

- **Fields Modified:** {len(changes.get('modified_fields', {}))}
- **Fields Added:** {len(changes.get('added_fields', {}))}
- **Fields Removed:** {len(changes.get('removed_fields', {}))}

---

"""
    
    # Modified fields
    if changes.get('modified_fields'):
        changelog += """## Updated Fields

| Field | Old Value | New Value | Type |
|-------|-----------|-----------|------|
"""
        for field_path, change_info in sorted(changes['modified_fields'].items()):
            field_name = format_field_name(field_path)
            old_val = format_value(change_info['old_value'])
            new_val = format_value(change_info['new_value'])
            
            # Truncate long values
            old_val = (old_val[:50] + '...') if len(old_val) > 50 else old_val
            new_val = (new_val[:50] + '...') if len(new_val) > 50 else new_val
            
            changelog += f"| {field_name} | `{old_val}` | `{new_val}` | Updated |\n"
        
        changelog += "\n"
    
    # Added fields
    if changes.get('added_fields'):
        changelog += """## Newly Added Fields

"""
        for field_path, value in sorted(changes['added_fields'].items()):
            field_name = format_field_name(field_path)
            val = format_value(value)
            val = (val[:60] + '...') if len(val) > 60 else val
            
            changelog += f"- **{field_name}**: `{val}`\n"
        
        changelog += "\n"
    
    # Removed fields
    if changes.get('removed_fields'):
        changelog += """## Removed Fields

"""
        for field_path, value in sorted(changes['removed_fields'].items()):
            field_name = format_field_name(field_path)
            
            changelog += f"- {field_name}\n"
        
        changelog += "\n"
    
    # Detailed sections
    changelog += """## Detailed Changes

"""
    
    # Business hours changes
    bh_changes = {k: v for k, v in changes.get('modified_fields', {}).items() if 'business_hour' in k}
    if bh_changes:
        changelog += """### Business Hours Configuration

"""
        if 'business_hours.start' in changes['modified_fields']:
            change = changes['modified_fields']['business_hours.start']
            changelog += f"- **Opening Time**: {format_value(change['old_value'])} → {format_value(change['new_value'])}\n"
        
        if 'business_hours.end' in changes['modified_fields']:
            change = changes['modified_fields']['business_hours.end']
            changelog += f"- **Closing Time**: {format_value(change['old_value'])} → {format_value(change['new_value'])}\n"
        
        if 'business_hours.timezone' in changes['modified_fields']:
            change = changes['modified_fields']['business_hours.timezone']
            changelog += f"- **Timezone**: {format_value(change['old_value'])} → {format_value(change['new_value'])}\n"
        
        if 'business_hours.days' in changes['modified_fields']:
            change = changes['modified_fields']['business_hours.days']
            old_days = format_value(change['old_value'])
            new_days = format_value(change['new_value'])
            changelog += f"- **Operating Days**: {old_days} → {new_days}\n"
        
        changelog += "\n"
    
    # Services changes
    services_change = changes['modified_fields'].get('services_supported')
    if services_change:
        changelog += """### Services Configuration

"""
        old_services = format_value(services_change['old_value'])
        new_services = format_value(services_change['new_value'])
        changelog += f"- **Supported Services**: {old_services} → {new_services}\n\n"
    
    # Emergency configuration changes
    emergency_changes = {k: v for k, v in changes.get('modified_fields', {}).items() if 'emergency' in k}
    if emergency_changes:
        changelog += """### Emergency Handling Configuration

"""
        if 'emergency_definition' in changes['modified_fields']:
            change = changes['modified_fields']['emergency_definition']
            changelog += f"- **Emergency Definition**: Updated\n"
        
        if 'emergency_routing_rules' in changes['modified_fields']:
            change = changes['modified_fields']['emergency_routing_rules']
            old = format_value(change['old_value'])[:60]
            new = format_value(change['new_value'])[:60]
            changelog += f"- **Emergency Routing**: Updated\n"
        
        changelog += "\n"
    
    # Transfer rules changes
    transfer_changes = {k: v for k, v in changes.get('modified_fields', {}).items() if 'transfer' in k}
    if transfer_changes:
        changelog += """### Call Transfer Configuration

"""
        if 'call_transfer_rules.timeout' in changes['modified_fields']:
            change = changes['modified_fields']['call_transfer_rules.timeout']
            changelog += f"- **Transfer Timeout**: {format_value(change['old_value'])}s → {format_value(change['new_value'])}s\n"
        
        if 'call_transfer_rules.retries' in changes['modified_fields']:
            change = changes['modified_fields']['call_transfer_rules.retries']
            changelog += f"- **Retry Attempts**: {format_value(change['old_value'])} → {format_value(change['new_value'])}\n"
        
        if 'call_transfer_rules.fallback_message' in changes['modified_fields']:
            changelog += f"- **Fallback Message**: Updated\n"
        
        changelog += "\n"
    
    # Questions/unknowns resolved
    if 'questions_or_unknowns' in changes['modified_fields']:
        change = changes['modified_fields']['questions_or_unknowns']
        old_qs = change['old_value']
        new_qs = change['new_value']
        
        if isinstance(old_qs, list) and isinstance(new_qs, list):
            resolved = [q for q in old_qs if q not in new_qs]
            added = [q for q in new_qs if q not in old_qs]
            
            if resolved:
                changelog += """### Questions Resolved

"""
                for q in resolved:
                    changelog += f"- ✓ {q}\n"
                changelog += "\n"
            
            if added:
                changelog += """### New Questions

"""
                for q in added:
                    changelog += f"- {q}\n"
                changelog += "\n"
    
    # Footer
    changelog += """---

## Notes

- All changes were automatically detected by comparing v1 and v2 configurations.
- Timestamps indicate when this changelog was generated.
- For more details, refer to the account_memo.json files in each version folder.

"""
    
    return changelog

def main():
    """Command line interface for changelog generation."""
    if len(sys.argv) < 3:
        print("Usage: python generate_changelog.py <v1_memo.json> <v2_memo.json> [changes.json]")
        sys.exit(1)
    
    v1_file = sys.argv[1]
    v2_file = sys.argv[2]
    changes_file = sys.argv[3] if len(sys.argv) > 3 else None
    
    try:
        v1_memo = load_json(v1_file)
        v2_memo = load_json(v2_file)
        
        # If changes file provided, load it; otherwise compute
        if changes_file:
            changes_data = load_json(changes_file)
            changes = changes_data.get('changes', changes_data)
        else:
            # Recompute changes
            from scripts.apply_updates import detect_changes
            changes = detect_changes(v1_memo, v2_memo)
        
        changelog = generate_changelog_markdown(v1_memo, v2_memo, changes)
        print(changelog)
        
    except Exception as e:
        logger.error(f"Failed to generate changelog: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
