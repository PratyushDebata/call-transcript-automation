"""
Apply updates from onboarding call to create v2 of account configuration.

Compares v1 (from demo) with extracted onboarding data and creates v2,
tracking all changes for the changelog.
"""

import json
import sys
import os
# allow imports from parent directory
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from typing import Dict, Any
from copy import deepcopy

from utils.schema import get_empty_account_memo
from utils.helpers import (
    setup_logging, load_json, compare_dicts, flatten_dict, get_timestamp
)

logger = setup_logging(__name__)

def merge_memo_updates(v1_memo: Dict[str, Any], onboarding_updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Merge onboarding call data into v1 memo to create v2.
    
    Rules:
    - Preserve all v1 data
    - Update fields from onboarding that have values
    - Merge lists (services, days, constraints)
    - Keep questions from both versions
    """
    logger.info("Merging v1 memo with onboarding updates")
    
    v2_memo = deepcopy(v1_memo)
    v2_memo["updated_at"] = get_timestamp()
    
    # Direct field updates (overwrite if not empty in onboarding)
    direct_fields = [
        "company_name",
        "office_address",
        "emergency_routing_rules",
        "non_emergency_routing_rules",
        "after_hours_flow_summary",
        "office_hours_flow_summary",
        "notes"
    ]
    
    for field in direct_fields:
        if field in onboarding_updates and onboarding_updates[field]:
            old_val = v2_memo.get(field, "")
            if onboarding_updates[field] != old_val:
                v2_memo[field] = onboarding_updates[field]
                logger.debug(f"Updated {field}")
    
    # Business hours merge
    if "business_hours" in onboarding_updates:
        ob_bh = onboarding_updates["business_hours"]
        
        # Update hours if specified
        if ob_bh.get("start"):
            v2_memo["business_hours"]["start"] = ob_bh["start"]
        if ob_bh.get("end"):
            v2_memo["business_hours"]["end"] = ob_bh["end"]
        if ob_bh.get("timezone"):
            v2_memo["business_hours"]["timezone"] = ob_bh["timezone"]
        
        # Merge days
        if ob_bh.get("days"):
            for day in ob_bh["days"]:
                if day not in v2_memo["business_hours"]["days"]:
                    v2_memo["business_hours"]["days"].append(day)
    
    # Merge list fields (don't duplicate)
    list_fields = ["services_supported", "emergency_definition", "integration_constraints"]
    
    for field in list_fields:
        if field in onboarding_updates and onboarding_updates[field]:
            for item in onboarding_updates[field]:
                if item not in v2_memo[field]:
                    v2_memo[field].append(item)
    
    # Update transfer rules if specified
    if "call_transfer_rules" in onboarding_updates:
        ob_rules = onboarding_updates["call_transfer_rules"]
        if ob_rules.get("timeout"):
            v2_memo["call_transfer_rules"]["timeout"] = ob_rules["timeout"]
        if ob_rules.get("retries"):
            v2_memo["call_transfer_rules"]["retries"] = ob_rules["retries"]
        if ob_rules.get("fallback_message"):
            v2_memo["call_transfer_rules"]["fallback_message"] = ob_rules["fallback_message"]
    
    # Merge questions/unknowns
    new_questions = onboarding_updates.get("questions_or_unknowns", [])
    for q in new_questions:
        if q not in v2_memo["questions_or_unknowns"]:
            v2_memo["questions_or_unknowns"].append(q)
    
    # Remove questions that were answered (detected by being mentioned in other fields)
    resolved_questions = []
    if v2_memo.get("office_address"):
        resolved_questions.append("Office address not mentioned in transcript")
    if v2_memo.get("business_hours", {}).get("timezone"):
        resolved_questions.append("Timezone not clearly specified")
    
    v2_memo["questions_or_unknowns"] = [
        q for q in v2_memo["questions_or_unknowns"] 
        if q not in resolved_questions
    ]
    
    # Add onboarding note
    v2_memo["notes"] += f" [Updated during onboarding call]"
    
    return v2_memo

def detect_changes(v1_memo: Dict[str, Any], v2_memo: Dict[str, Any]) -> Dict[str, Any]:
    """
    Detect all changes between v1 and v2.
    Returns structured change log.
    """
    logger.info("Detecting changes between v1 and v2")
    
    # Flatten both for easier comparison
    v1_flat = flatten_dict(v1_memo)
    v2_flat = flatten_dict(v2_memo)
    
    changes = {
        "modified_fields": {},
        "added_fields": {},
        "removed_fields": {}
    }
    
    # Find modifications
    for key, v2_val in v2_flat.items():
        if key in v1_flat:
            v1_val = v1_flat[key]
            if v1_val != v2_val:
                # Skip timestamp fields
                if "updated_at" not in key and "created_at" not in key:
                    changes["modified_fields"][key] = {
                        "old_value": v1_val,
                        "new_value": v2_val,
                        "field_type": "updated"
                    }
    
    # Find additions (unlikely in our use case)
    for key, v2_val in v2_flat.items():
        if key not in v1_flat:
            if "updated_at" not in key:
                changes["added_fields"][key] = v2_val
    
    # Find removals (unlikely)
    for key, v1_val in v1_flat.items():
        if key not in v2_flat:
            changes["removed_fields"][key] = v1_val
    
    return changes

def apply_updates(v1_memo: Dict[str, Any], onboarding_transcript: str, 
                 should_extract: bool = True) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Main function to apply onboarding updates to v1 memo.
    
    If should_extract is True, extracts data from transcript first.
    Otherwise expects v1_memo to already contain merged data.
    """
    from scripts.extract_account_data import extract_account_data
    
    logger.info("Starting update application process")
    
    if should_extract:
        # Extract data from onboarding transcript
        extracted = extract_account_data(
            onboarding_transcript,
            v1_memo["account_id"],
            v1_memo["company_name"]
        )
    else:
        extracted = onboarding_transcript
    
    # Merge the data
    v2_memo = merge_memo_updates(v1_memo, extracted)
    
    # Detect changes
    changes = detect_changes(v1_memo, v2_memo)
    
    logger.info(f"Applied updates: {len(changes['modified_fields'])} fields modified")
    
    return v2_memo, changes

def main():
    """Command line interface for applying updates."""
    if len(sys.argv) < 3:
        print("Usage: python apply_updates.py <v1_memo.json> <onboarding_data.json>")
        print("       Or: python apply_updates.py <v1_memo.json> --from-transcript <transcript.txt>")
        sys.exit(1)
    
    v1_file = sys.argv[1]
    
    try:
        v1_memo = load_json(v1_file)
        
        if "--from-transcript" in sys.argv:
            # Extract from transcript
            transcript_idx = sys.argv.index("--from-transcript") + 1
            if transcript_idx >= len(sys.argv):
                print("Error: transcript file path required after --from-transcript")
                sys.exit(1)
            
            from utils.helpers import load_transcript
            transcript = load_transcript(sys.argv[transcript_idx])
            v2_memo, changes = apply_updates(v1_memo, transcript, should_extract=True)
        else:
            # Load extracted data
            extracted_file = sys.argv[2]
            extracted = load_json(extracted_file)
            v2_memo, changes = apply_updates(v1_memo, extracted, should_extract=False)
        
        output = {
            "v2_memo": v2_memo,
            "changes_detected": changes
        }
        
        print(json.dumps(output, indent=2))
        
    except Exception as e:
        logger.error(f"Failed to apply updates: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
