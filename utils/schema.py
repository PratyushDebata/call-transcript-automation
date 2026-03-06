"""
Schema definitions for account memos and agent specifications.
Defines the JSON structure for all outputs.
"""

from typing import Dict, List, Optional, Any

# Account Memo Schema
ACCOUNT_MEMO_SCHEMA = {
    "account_id": str,
    "company_name": str,
    "business_hours": {
        "days": List[str],  # ["Monday", "Tuesday", ...]
        "start": str,  # "09:00"
        "end": str,  # "17:00"
        "timezone": str  # "EST", "PST", etc
    },
    "office_address": str,
    "services_supported": List[str],
    "emergency_definition": List[str],
    "emergency_routing_rules": str,
    "non_emergency_routing_rules": str,
    "call_transfer_rules": {
        "timeout": int,  # seconds
        "retries": int,
        "fallback_message": str
    },
    "integration_constraints": List[str],
    "after_hours_flow_summary": str,
    "office_hours_flow_summary": str,
    "questions_or_unknowns": List[str],
    "notes": str,
    "created_at": str,
    "updated_at": str
}

# Retell Agent Spec Schema
AGENT_SPEC_SCHEMA = {
    "agent_name": str,
    "voice_style": str,
    "version": str,
    "system_prompt": str,
    "variables": {
        "timezone": str,
        "business_hours": Dict[str, Any],
        "office_address": str,
        "emergency_routing": str
    },
    "call_transfer_protocol": str,
    "fallback_protocol": str,
    "tool_invocation_placeholders": List[str],
    "created_at": str
}

def get_empty_account_memo(account_id: str, company_name: str) -> Dict[str, Any]:
    """Returns an empty account memo template."""
    from datetime import datetime
    now = datetime.utcnow().isoformat()
    
    return {
        "account_id": account_id,
        "company_name": company_name,
        "business_hours": {
            "days": [],
            "start": "",
            "end": "",
            "timezone": ""
        },
        "office_address": "",
        "services_supported": [],
        "emergency_definition": [],
        "emergency_routing_rules": "",
        "non_emergency_routing_rules": "",
        "call_transfer_rules": {
            "timeout": 30,
            "retries": 2,
            "fallback_message": ""
        },
        "integration_constraints": [],
        "after_hours_flow_summary": "",
        "office_hours_flow_summary": "",
        "questions_or_unknowns": [],
        "notes": "",
        "created_at": now,
        "updated_at": now
    }

def get_empty_agent_spec(agent_name: str, version: str) -> Dict[str, Any]:
    """Returns an empty agent spec template."""
    from datetime import datetime
    now = datetime.utcnow().isoformat()
    
    return {
        "agent_name": agent_name,
        "voice_style": "professional",
        "version": version,
        "system_prompt": "",
        "variables": {
            "timezone": "",
            "business_hours": {},
            "office_address": "",
            "emergency_routing": ""
        },
        "call_transfer_protocol": "",
        "fallback_protocol": "",
        "tool_invocation_placeholders": [],
        "created_at": now
    }

def validate_account_memo(memo: Dict[str, Any]) -> tuple[bool, List[str]]:
    """
    Validates account memo against schema.
    Returns (is_valid, errors).
    """
    errors = []
    required_fields = [
        "account_id", "company_name", "business_hours",
        "office_address", "services_supported"
    ]
    
    for field in required_fields:
        if field not in memo or not memo[field]:
            if field not in ["office_address"]:  # office_address can be empty
                errors.append(f"Missing or empty required field: {field}")
    
    return len(errors) == 0, errors

def validate_agent_spec(spec: Dict[str, Any]) -> tuple[bool, List[str]]:
    """
    Validates agent spec against schema.
    Returns (is_valid, errors).
    """
    errors = []
    required_fields = ["agent_name", "version", "system_prompt", "variables"]
    
    for field in required_fields:
        if field not in spec or not spec[field]:
            errors.append(f"Missing or empty required field: {field}")
    
    return len(errors) == 0, errors
