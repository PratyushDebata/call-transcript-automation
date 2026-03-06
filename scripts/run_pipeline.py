"""
Main orchestration script for the call transcript automation pipeline.

Runs all pipelines:
- Pipeline A: Demo calls → Account memos + Agent specs (v1)
- Pipeline B: Onboarding calls → Updated memos + Agent specs (v2) + Changelogs

Execute with: python run_pipeline.py
"""

import os
import sys
# ensure project root in path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import json
from pathlib import Path
from typing import Dict, Any, Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.helpers import (
    setup_logging, load_transcript, load_json, save_json, save_markdown,
    generate_account_id, get_account_folder, list_transcripts,
    extract_company_name_from_filename, is_demo_file, is_onboarding_file
)
from scripts.extract_account_data import extract_account_data
from scripts.generate_agent_prompt import generate_agent_spec
from scripts.apply_updates import apply_updates, detect_changes
from scripts.generate_changelog import generate_changelog_markdown

logger = setup_logging(__name__)

# Configuration
# Base directory should be project root, not scripts folder
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASETS_DIR = os.path.join(BASE_DIR, "datasets")
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")

DEMO_CALLS_DIR = os.path.join(DATASETS_DIR, "demo_calls")
ONBOARDING_CALLS_DIR = os.path.join(DATASETS_DIR, "onboarding_calls")
# let helper add "accounts" to the outputs path
ACCOUNTS_OUTPUT_DIR = OUTPUTS_DIR

class TranscriptPipeline:
    """Main pipeline orchestrator."""
    
    def __init__(self):
        self.logger = logger
        self.accounts_processed = []
        self.errors = []
    
    def ensure_directories(self):
        """Create necessary directories."""
        for directory in [DEMO_CALLS_DIR, ONBOARDING_CALLS_DIR, ACCOUNTS_OUTPUT_DIR]:
            Path(directory).mkdir(parents=True, exist_ok=True)
        self.logger.info("Directory structure ready")
    
    def run_demo_pipeline(self, transcript_file: str) -> Optional[Dict[str, Any]]:
        """
        Pipeline A: Process demo call transcript.
        
        Steps:
        1. Load transcript
        2. Extract account data
        3. Generate account ID and company name
        4. Generate agent spec
        5. Save v1 outputs
        """
        self.logger.info(f"[DEMO PIPELINE] Processing: {transcript_file}")
        
        try:
            # Load transcript
            transcript_text = load_transcript(transcript_file)
            self.logger.debug("Transcript loaded")
            
            # Generate account ID and company name
            filename = os.path.basename(transcript_file)
            company_name = extract_company_name_from_filename(filename)
            account_id = generate_account_id(company_name)
            
            self.logger.info(f"Generated account_id: {account_id}, company: {company_name}")
            
            # Check if account already processed
            account_folder = get_account_folder(ACCOUNTS_OUTPUT_DIR, account_id)
            if os.path.exists(account_folder):
                self.logger.warning(f"Account {account_id} already exists. Using existing v1.")
                v1_memo_path = os.path.join(account_folder, "v1", "account_memo.json")
                if os.path.exists(v1_memo_path):
                    v1_memo = load_json(v1_memo_path)
                    return {
                        "account_id": account_id,
                        "company_name": company_name,
                        "memo": v1_memo,
                        "is_new": False
                    }
            
            # Extract account data
            account_memo = extract_account_data(transcript_text, account_id, company_name)
            self.logger.info("Account data extracted")
            
            # Generate agent spec
            agent_spec = generate_agent_spec(account_memo, "v1")
            self.logger.info("Agent spec generated")
            
            # Save outputs
            account_folder = get_account_folder(ACCOUNTS_OUTPUT_DIR, account_id)
            v1_folder = os.path.join(account_folder, "v1")
            
            memo_path = os.path.join(v1_folder, "account_memo.json")
            spec_path = os.path.join(v1_folder, "agent_spec.json")
            
            save_json(account_memo, memo_path)
            save_json(agent_spec, spec_path)
            
            self.logger.info(f"✓ Saved v1 outputs to {v1_folder}")
            
            return {
                "account_id": account_id,
                "company_name": company_name,
                "memo": account_memo,
                "spec": agent_spec,
                "is_new": True
            }
            
        except Exception as e:
            self.logger.error(f"✗ Error in demo pipeline: {e}")
            self.errors.append(f"Demo {os.path.basename(transcript_file)}: {e}")
            return None
    
    def run_onboarding_pipeline(self, v1_result: Dict[str, Any], transcript_file: str) -> Optional[Dict[str, Any]]:
        """
        Pipeline B: Process onboarding call transcript.
        
        Steps:
        1. Load v1 account memo
        2. Extract onboarding data
        3. Apply updates to create v2
        4. Generate new agent spec
        5. Generate changelog
        6. Save all outputs
        """
        self.logger.info(f"[ONBOARDING PIPELINE] Processing: {transcript_file}")
        
        try:
            account_id = v1_result["account_id"]
            company_name = v1_result["company_name"]
            v1_memo = v1_result["memo"]
            
            # Load transcript
            transcript_text = load_transcript(transcript_file)
            self.logger.debug("Onboarding transcript loaded")
            
            # Extract onboarding data
            onboarding_data = extract_account_data(transcript_text, account_id, company_name)
            self.logger.info("Onboarding data extracted")
            
            # Apply updates
            v2_memo, changes = apply_updates(v1_memo, onboarding_data, should_extract=False)
            self.logger.info("Updates applied to create v2")
            
            # Generate new agent spec
            v2_spec = generate_agent_spec(v2_memo, "v2")
            self.logger.info("v2 Agent spec generated")
            
            # Generate changelog
            changelog = generate_changelog_markdown(v1_memo, v2_memo, changes)
            self.logger.info("Changelog generated")
            
            # Save outputs
            account_folder = get_account_folder(ACCOUNTS_OUTPUT_DIR, account_id)
            v2_folder = os.path.join(account_folder, "v2")
            
            memo_path = os.path.join(v2_folder, "account_memo.json")
            spec_path = os.path.join(v2_folder, "agent_spec.json")
            changelog_path = os.path.join(account_folder, "changelog.md")
            
            save_json(v2_memo, memo_path)
            save_json(v2_spec, spec_path)
            save_markdown(changelog, changelog_path)
            
            self.logger.info(f"✓ Saved v2 outputs to {v2_folder}")
            self.logger.info(f"✓ Saved changelog to {changelog_path}")
            
            return {
                "account_id": account_id,
                "company_name": company_name,
                "v1_memo": v1_memo,
                "v2_memo": v2_memo,
                "v2_spec": v2_spec,
                "changes": changes,
                "changelog_path": changelog_path
            }
            
        except Exception as e:
            self.logger.error(f"✗ Error in onboarding pipeline: {e}")
            self.errors.append(f"Onboarding {os.path.basename(transcript_file)}: {e}")
            return None
    
    def match_transcripts(self) -> Dict[str, tuple]:
        """
        Match demo calls with onboarding calls by account.
        Returns dict of {account_id: (demo_file, onboarding_file)}
        """
        demo_files = list_transcripts(DEMO_CALLS_DIR)
        onboarding_files = list_transcripts(ONBOARDING_CALLS_DIR)
        
        matches = {}
        
        for demo_file in demo_files:
            demo_name = extract_company_name_from_filename(os.path.basename(demo_file))
            account_id = generate_account_id(demo_name)
            
            # Find matching onboarding file
            matching_onboarding = None
            for ob_file in onboarding_files:
                ob_name = extract_company_name_from_filename(os.path.basename(ob_file))
                if ob_name.lower() == demo_name.lower():
                    matching_onboarding = ob_file
                    break
            
            if matching_onboarding:
                matches[account_id] = (demo_file, matching_onboarding)
            else:
                matches[account_id] = (demo_file, None)
        
        return matches
    
    def run_full_pipeline(self):
        """Execute complete automation pipeline."""
        self.logger.info("=" * 60)
        self.logger.info("Starting Call Transcript Automation Pipeline")
        self.logger.info("=" * 60)
        
        # Setup
        self.ensure_directories()
        
        # Match transcripts
        matches = self.match_transcripts()
        self.logger.info(f"Found {len(matches)} account(s) to process")
        
        if not matches:
            self.logger.warning("No transcripts found in datasets/")
            self.logger.info("Copy demo transcripts to datasets/demo_calls/")
            self.logger.info("Copy onboarding transcripts to datasets/onboarding_calls/")
            return
        
        # Process each account
        for account_id, (demo_file, onboarding_file) in matches.items():
            self.logger.info(f"\n{'='*60}")
            self.logger.info(f"Processing Account: {account_id}")
            self.logger.info(f"{'='*60}")
            
            # Pipeline A - Demo
            demo_result = self.run_demo_pipeline(demo_file)
            
            if not demo_result:
                continue
            
            self.accounts_processed.append({
                "account_id": account_id,
                "demo_processed": True,
                "onboarding_processed": False
            })
            
            # Pipeline B - Onboarding (if exists)
            if onboarding_file:
                onboarding_result = self.run_onboarding_pipeline(demo_result, onboarding_file)
                
                if onboarding_result:
                    self.accounts_processed[-1]["onboarding_processed"] = True
            else:
                self.logger.info(f"No onboarding file found for {account_id}")
        
        # Summary
        self.print_summary()
    
    def print_summary(self):
        """Print execution summary."""
        self.logger.info(f"\n{'='*60}")
        self.logger.info("Pipeline Execution Summary")
        self.logger.info(f"{'='*60}")
        
        self.logger.info(f"Accounts Processed: {len(self.accounts_processed)}")
        
        demo_count = sum(1 for a in self.accounts_processed if a["demo_processed"])
        onboarding_count = sum(1 for a in self.accounts_processed if a["onboarding_processed"])
        
        self.logger.info(f"  - Demo pipelines completed: {demo_count}")
        self.logger.info(f"  - Onboarding pipelines completed: {onboarding_count}")
        
        if self.errors:
            self.logger.warning(f"\nErrors Encountered: {len(self.errors)}")
            for error in self.errors:
                self.logger.warning(f"  - {error}")
        else:
            self.logger.info("\n✓ All pipelines completed successfully!")
        
        self.logger.info(f"\nOutputs saved to: {ACCOUNTS_OUTPUT_DIR}")
        self.logger.info(f"{'='*60}\n")

def main():
    """Main entry point."""
    try:
        pipeline = TranscriptPipeline()
        pipeline.run_full_pipeline()
        
        if pipeline.errors:
            sys.exit(1)
        
    except KeyboardInterrupt:
        logger.info("\nPipeline interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
