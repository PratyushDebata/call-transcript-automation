"""
Generate Retell AI agent specifications from account memos.

Creates system prompts with business hours and after-hours call flows,
and agent configuration JSON.
"""

import json
import sys
import os
# ensure modules from project can be imported
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from typing import Dict, Any

from utils.schema import get_empty_agent_spec, validate_agent_spec
from utils.helpers import setup_logging, load_json

logger = setup_logging(__name__)

BUSINESS_HOURS_FLOW_TEMPLATE = """You are a professional customer service agent for {company_name}.

**Business Hours Call Flow:**

1. **Greeting**: "Thank you for calling {company_name}. How can I help you today?"

2. **Identify Purpose**: Listen to customer's request and ask clarifying questions if needed.
   - What is the main reason for your call?
   - Are you a current customer or interested in our services?

3. **Collect Information**:
   - Name: "May I have your full name please?"
   - Phone: "What's the best number to reach you?"
   - Account details if applicable

4. **Route or Handle**:
   - If within your capability: Begin resolving the issue
   - If transfer needed: "Let me connect you with someone who can better assist you."
   - Supported services: {services}
   - Business hours: {business_hours_info}

5. **Escalation & Fallback**:
   - Transfer timeout: {transfer_timeout} seconds
   - If transfer fails: "I apologize, all our agents are currently busy. I'll leave a message for the team to call you back shortly."
   - Fallback: Try again or suggest leaving a callback message

6. **Confirm Next Steps**:
   - "Is there anything else I can help you with today?"
   - Summarize resolution or next steps
   - Confirm callback details if applicable

7. **Close**:
   - "Thank you for calling {company_name}. Have a great day!"
"""

AFTER_HOURS_FLOW_TEMPLATE = """**After Hours Call Flow:**

1. **Greeting**: "Thank you for calling {company_name}. Our office is currently closed. 
   We're available {business_hours_info}."

2. **Identify Urgency**:
   - "Is this an emergency or urgent matter?"
   - Listen for key indicators: system down, severe issue, time-sensitive

3. **If Emergency**:
   - Collect: Name, Phone, Issue description
   - "I understand this is urgent. Let me try to connect you with our emergency team."
   - Attempt emergency routing
   - If successful: Transfer and monitor
   - If unsuccessful: "I apologize. Our emergency line is not available right now. 
     I'm documenting your issue and someone will call you back within {emergency_callback_time}."

4. **If Non-Emergency**:
   - "Thanks for understanding. Can I collect some information for our team?"
   - Name, Phone, Email
   - Issue summary: "Could you briefly describe what you need help with?"
   - Best time to call back
   - "We'll have someone contact you during business hours tomorrow."

5. **Confirm Details**:
   - Repeat back: Name, phone, issue
   - "Is there anything else I should note?"

6. **Assure & Close**:
   - "Thank you for reaching out to {company_name}. We'll follow up with you {follow_up_time}."
   - Do not disconnect abruptly; thank them again
"""

def generate_system_prompt(account_memo: Dict[str, Any], version: str = "v1") -> str:
    """
    Generate system prompt for Retell agent based on account memo.
    """
    logger.info(f"Generating system prompt for {account_memo['company_name']} ({version})")
    
    company_name = account_memo.get("company_name", "Our Company")
    services = ", ".join(account_memo.get("services_supported", ["support"]))
    
    # Format business hours info
    bh = account_memo.get("business_hours", {})
    days = ", ".join(bh.get("days", ["Monday-Friday"]))
    start = bh.get("start", "09:00")
    end = bh.get("end", "17:00")
    tz = bh.get("timezone", "EST")
    business_hours_info = f"{days}, {start}-{end} {tz}"
    
    # Transfer rules
    transfer_timeout = account_memo.get("call_transfer_rules", {}).get("timeout", 30)
    
    # Build the prompt
    prompt = BUSINESS_HOURS_FLOW_TEMPLATE.format(
        company_name=company_name,
        services=services,
        business_hours_info=business_hours_info,
        transfer_timeout=transfer_timeout
    )
    
    prompt += "\n\n" + AFTER_HOURS_FLOW_TEMPLATE.format(
        company_name=company_name,
        business_hours_info=business_hours_info,
        emergency_callback_time="30 minutes",
        follow_up_time="first thing during business hours"
    )
    
    # Add special handling
    prompt += f"\n\n**Special Instructions:**\n\n"
    
    if account_memo.get("office_address"):
        prompt += f"- Office location: {account_memo['office_address']}\n"
    
    if account_memo.get("emergency_definition"):
        prompt += f"- Emergency definition: {account_memo['emergency_definition'][0]}\n"
    
    if account_memo.get("integration_constraints"):
        prompt += "- Technical constraints: "
        constraints = ", ".join(account_memo['integration_constraints'][:2])
        prompt += constraints + "\n"
    
    prompt += f"\n- Version: {version}\n"
    prompt += f"- Last updated: {account_memo.get('updated_at', 'unknown')}\n"
    
    return prompt

def generate_call_transfer_protocol(account_memo: Dict[str, Any]) -> str:
    """Generate call transfer protocol from account memo."""
    rules = account_memo.get("call_transfer_rules", {})
    
    protocol = f"""1. When transfer is needed, notify customer with: "Let me connect you with the right department."
2. Use transfer timeout of {rules.get('timeout', 30)} seconds
3. Retry up to {rules.get('retries', 2)} times
4. If all retries fail, use fallback: "{rules.get('fallback_message', 'Unable to connect you at this time.')}"
5. Always keep customer informed of status during transfer
6. Document transfer attempt in logs"""
    
    return protocol

def generate_fallback_protocol(account_memo: Dict[str, Any]) -> str:
    """Generate fallback protocol."""
    fallback = account_memo.get("call_transfer_rules", {}).get("fallback_message", 
                                "We're unable to reach an agent right now.")
    
    protocol = f"""1. Primary fallback message: "{fallback}"
2. Offer voicemail or callback option
3. Collect customer's contact information
4. Repeat back contact details for confirmation
5. Assure customer of follow-up
6. Thank customer for their patience"""
    
    return protocol

def generate_agent_spec(account_memo: Dict[str, Any], version: str = "v1") -> Dict[str, Any]:
    """
    Generate complete agent specification from account memo.
    """
    logger.info(f"Generating agent spec for {account_memo['company_name']} ({version})")
    
    agent_name = f"{account_memo['company_name'].replace(' ', '_')}_agent"
    
    spec = get_empty_agent_spec(agent_name, version)
    spec["voice_style"] = "professional_and_empathetic"
    spec["system_prompt"] = generate_system_prompt(account_memo, version)
    
    # Set variables
    bh = account_memo.get("business_hours", {})
    spec["variables"] = {
        "timezone": bh.get("timezone", "EST"),
        "business_hours": {
            "days": bh.get("days", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]),
            "start": bh.get("start", "09:00"),
            "end": bh.get("end", "17:00")
        },
        "office_address": account_memo.get("office_address", "Not specified"),
        "emergency_routing": account_memo.get("emergency_routing_rules", "Not specified")
    }
    
    # Set protocols
    spec["call_transfer_protocol"] = generate_call_transfer_protocol(account_memo)
    spec["fallback_protocol"] = generate_fallback_protocol(account_memo)
    
    # Tool placeholders (even though we don't actually use tools, these are for reference)
    spec["tool_invocation_placeholders"] = [
        "[TRANSFER_TO_DEPARTMENT]",
        "[LOG_CALL_DETAILS]",
        "[SCHEDULE_CALLBACK]",
        "[CHECK_SYSTEM_STATUS]"
    ]
    
    # Validate
    is_valid, errors = validate_agent_spec(spec)
    if not is_valid:
        logger.warning(f"Agent spec validation warnings: {errors}")
    
    return spec

def main():
    """Command line interface for agent spec generation."""
    if len(sys.argv) < 2:
        print("Usage: python generate_agent_prompt.py <account_memo_json> [version]")
        sys.exit(1)
    
    memo_file = sys.argv[1]
    version = sys.argv[2] if len(sys.argv) > 2 else "v1"
    
    try:
        memo = load_json(memo_file)
        spec = generate_agent_spec(memo, version)
        
        print(json.dumps(spec, indent=2))
        
    except Exception as e:
        logger.error(f"Failed to generate agent spec: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
