"""
Extract structured account data from demo call transcripts.

This module uses rule-based extraction to parse call transcripts and
extract key business information into a structured JSON format.
"""

import re
import sys
import os
# add project root to path for module imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from typing import Dict, Any, List
from datetime import datetime

from utils.schema import get_empty_account_memo
from utils.helpers import (
    setup_logging, load_transcript, extract_keywords, 
    extract_lines_with_keyword, extract_between_markers
)

logger = setup_logging(__name__)

# Define patterns for common information extraction
TIMEZONE_PATTERNS = {
    r'\bEST\b|\bEastern\b': 'EST',
    r'\bCST\b|\bCentral\b': 'CST',
    r'\bMST\b|\bMountain\b': 'MST',
    r'\bPST\b|\bPacific\b': 'PST',
    r'\bUTC\b|\bGMT\b': 'UTC',
}

HOURS_PATTERN = r'(\d{1,2}):(\d{2})\s*(am|pm|AM|PM|a\.m\.|p\.m\.)'
BUSINESS_DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

SERVICE_KEYWORDS = {
    'customer support': ['support', 'help', 'issue', 'problem'],
    'sales': ['sales', 'quote', 'pricing', 'purchase'],
    'scheduling': ['appointment', 'schedule', 'booking'],
    'billing': ['invoice', 'payment', 'bill', 'charge'],
    'technical support': ['technical', 'bug', 'error', 'troubleshoot'],
    'account management': ['account', 'password', 'reset', 'login'],
}

def extract_timezone(text: str) -> str:
    """Extract timezone from transcript."""
    for pattern, tz in TIMEZONE_PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            return tz
    return ""

def extract_business_hours(text: str) -> Dict[str, Any]:
    """Extract business hours from transcript."""
    hours = {
        "days": [],
        "start": "",
        "end": "",
        "timezone": extract_timezone(text)
    }
    
    # Look for business hours mentions
    hour_lines = extract_lines_with_keyword(text.lower(), 'business hour')
    
    if not hour_lines:
        hour_lines = extract_lines_with_keyword(text.lower(), 'open')
    
    if not hour_lines:
        hour_lines = extract_lines_with_keyword(text.lower(), 'available')
    
    # Extract hours from lines
    for line in hour_lines:
        matches = re.findall(HOURS_PATTERN, line)
        if matches:
            for match in matches:
                hour, minute, period = match
                hour_24 = int(hour)
                if period.lower().startswith('p') and hour_24 != 12:
                    hour_24 += 12
                elif period.lower().startswith('a') and hour_24 == 12:
                    hour_24 = 0
                
                time_str = f"{hour_24:02d}:00"
                
                if not hours["start"] or hour_24 < int(hours["start"].split(':')[0]):
                    hours["start"] = time_str
                if not hours["end"] or hour_24 > int(hours["end"].split(':')[0]):
                    hours["end"] = time_str
    
    # Extract days
    for day in BUSINESS_DAYS:
        if day.lower() in text.lower():
            if day not in hours["days"]:
                hours["days"].append(day)
    
    # If no days found, assume Monday-Friday
    if not hours["days"]:
        hours["days"] = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    
    return hours

def extract_office_address(text: str) -> str:
    """Extract office address from transcript."""
    address_lines = extract_lines_with_keyword(text, 'address')
    
    if address_lines:
        # Take first address line and clean it
        address = address_lines[0]
        address = address.replace('Address:', '').replace('address:', '').strip()
        return address
    
    # Try to find street-like patterns
    lines = text.split('\n')
    for line in lines:
        if any(x in line for x in ['Street', 'Ave', 'Blvd', 'Road', 'Drive', 'Lane']):
            return line.strip()
    
    return ""

def extract_services(text: str) -> List[str]:
    """Extract supported services from transcript."""
    services = []
    text_lower = text.lower()
    
    for service, keywords in SERVICE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text_lower:
                if service not in services:
                    services.append(service)
                break
    
    return services if services else ["general support"]

def extract_emergency_definitions(text: str) -> List[str]:
    """Extract emergency-related definitions from transcript."""
    emergencies = []
    
    emergency_keywords = [
        'emergency',
        'urgent',
        'critical',
        'critical issue',
        'severe',
        'outage',
        'down',
        'critical problem'
    ]
    
    for keyword in emergency_keywords:
        if keyword.lower() in text.lower():
            # Try to extract context around keyword
            lines = extract_lines_with_keyword(text, keyword)
            if lines:
                emergencies.append(f"Mentioned in context: {lines[0][:80]}")
    
    return emergencies if emergencies else ["Not specified"]

def extract_routing_rules(text: str, is_emergency: bool = False) -> str:
    """Extract call routing rules from transcript."""
    if is_emergency:
        rule_keywords = ['emergency', 'urgent', 'critical']
    else:
        rule_keywords = ['route', 'transfer', 'queue', 'department']
    
    lines = extract_lines_with_keyword(text, rule_keywords[0])
    
    if lines:
        return lines[0]
    
    return "Not specified in transcript"

def extract_transfer_rules(text: str) -> Dict[str, Any]:
    """Extract call transfer rules from transcript."""
    rules = {
        "timeout": 30,
        "retries": 2,
        "fallback_message": "We're unable to reach an agent. Please leave a message."
    }
    
    # Look for timeout mentions
    timeout_matches = re.findall(r'(?:timeout|wait)\s+(?:for\s+)?(\d+)\s*(?:second|minute)', text, re.IGNORECASE)
    if timeout_matches:
        timeout_val = int(timeout_matches[0])
        if 'minute' in text[text.find(timeout_matches[0])-10:]:
            timeout_val *= 60
        rules["timeout"] = timeout_val
    
    # Look for retry mentions
    retry_matches = re.findall(r'(?:retries?|attempt)\s+(?:up\s+)?(?:to\s+)?(\d+)', text, re.IGNORECASE)
    if retry_matches:
        rules["retries"] = int(retry_matches[0])
    
    # Look for fallback message
    fallback_lines = extract_lines_with_keyword(text, 'fallback')
    if fallback_lines:
        rules["fallback_message"] = fallback_lines[0]
    
    return rules

def extract_integration_constraints(text: str) -> List[str]:
    """Extract any integration constraints mentioned."""
    constraints = []
    
    constraint_keywords = [
        'integration',
        'api',
        'constraint',
        'limitation',
        'requirement',
        'dependency'
    ]
    
    for keyword in constraint_keywords:
        lines = extract_lines_with_keyword(text, keyword)
        constraints.extend(lines[:1])  # Take first occurrence
    
    return constraints

def extract_call_flows(text: str) -> tuple[str, str]:
    """Extract office hours and after hours flow summaries."""
    office_hours_flow = "Standard business hours call flow: Greet caller, identify purpose, collect contact info, route to appropriate department."
    after_hours_flow = "After hours flow: Greet caller, identify if emergency, collect details, schedule follow-up during business hours."
    
    # Try to extract specific flow descriptions
    office_hours_lines = extract_lines_with_keyword(text, 'business hour')
    if office_hours_lines:
        office_hours_flow = office_hours_lines[0]
    
    after_hours_lines = extract_lines_with_keyword(text, 'after hour')
    if after_hours_lines:
        after_hours_flow = after_hours_lines[0]
    
    return office_hours_flow, after_hours_flow

def extract_account_data(transcript_text: str, account_id: str, company_name: str) -> Dict[str, Any]:
    """
    Main extraction function.
    Parses transcript and extracts structured data.
    """
    logger.info(f"Extracting data for account: {account_id} ({company_name})")
    
    memo = get_empty_account_memo(account_id, company_name)
    
    try:
        # Extract structured information
        memo["business_hours"] = extract_business_hours(transcript_text)
        memo["office_address"] = extract_office_address(transcript_text)
        memo["services_supported"] = extract_services(transcript_text)
        memo["emergency_definition"] = extract_emergency_definitions(transcript_text)
        memo["emergency_routing_rules"] = extract_routing_rules(transcript_text, is_emergency=True)
        memo["non_emergency_routing_rules"] = extract_routing_rules(transcript_text, is_emergency=False)
        memo["call_transfer_rules"] = extract_transfer_rules(transcript_text)
        memo["integration_constraints"] = extract_integration_constraints(transcript_text)
        
        office_hours_flow, after_hours_flow = extract_call_flows(transcript_text)
        memo["office_hours_flow_summary"] = office_hours_flow
        memo["after_hours_flow_summary"] = after_hours_flow
        
        # Add extraction notes
        memo["notes"] = f"Extracted from demo call transcript on {memo['created_at']}"
        
        # Identify unknowns
        unknowns = []
        if not memo["office_address"]:
            unknowns.append("Office address not mentioned in transcript")
        if not memo["emergency_definition"]:
            unknowns.append("Emergency definition criteria not explicitly stated")
        if not memo["business_hours"]["timezone"]:
            unknowns.append("Timezone not clearly specified")
        
        memo["questions_or_unknowns"] = unknowns
        
        logger.info(f"Successfully extracted data for {company_name}")
        return memo
        
    except Exception as e:
        logger.error(f"Error extracting data: {e}")
        raise

def main():
    """Command line interface for data extraction."""
    if len(sys.argv) < 2:
        print("Usage: python extract_account_data.py <transcript_file> [account_id] [company_name]")
        sys.exit(1)
    
    transcript_file = sys.argv[1]
    account_id = sys.argv[2] if len(sys.argv) > 2 else "unknown"
    company_name = sys.argv[3] if len(sys.argv) > 3 else "Unknown Company"
    
    try:
        transcript = load_transcript(transcript_file)
        data = extract_account_data(transcript, account_id, company_name)
        
        import json
        print(json.dumps(data, indent=2))
        
    except Exception as e:
        logger.error(f"Failed to extract data: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
