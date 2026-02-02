"""Verifier Agent - Validates that fixes resolve the original issues."""

import subprocess
import os
import tempfile
from typing import List, Optional
from ..models import Patch, VerificationResult, VerificationStatus
from .base import BaseAgent


class VerifierAgent(BaseAgent):
    """Validates that fixes resolve the original issues."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.repo_path = "."
    
    def process(self, patch: Patch) -> VerificationResult:
        """Verify that the patch resolves the issue."""
        self.log("Verifying patch effectiveness...")
        
        # For MVP, we'll do basic verification
        # In production, this would run tests in isolated environment
        
        verification_methods = []
        
        # Check if patch modifies requirements.txt
        requirements_changes = [
            change for change in patch.file_changes 
            if change.change_type == "requirements"
        ]
        
        if requirements_changes:
            result = self._verify_requirements_changes(requirements_changes)
            verification_methods.append("requirements_syntax_check")
        else:
            # For code changes, we can't easily verify without running tests
            result = VerificationResult(
                status=VerificationStatus.INCONCLUSIVE,
                confidence_score=0.5,
                verification_method="static_analysis_only",
                test_output="Code changes require manual testing"
            )
            verification_methods.append("static_analysis_only")
        
        result.verification_method = ", ".join(verification_methods)
        
        if result.status == VerificationStatus.PASSED:
            self.log_success("Patch verification passed")
        elif result.status == VerificationStatus.FAILED:
            self.log_error("Patch verification failed")
        else:
            self.log_warning("Patch verification inconclusive")
        
        return result
    
    def _verify_requirements_changes(
        self, 
        requirements_changes: List
    ) -> VerificationResult:
        """Verify requirements.txt changes."""
        
        try:
            # Create temporary file with new requirements
            with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as tmp_file:
                # Use the first requirements change (should only be one)
                tmp_file.write(requirements_changes[0].modified_content)
                tmp_requirements_path = tmp_file.name
            
            # Try to parse the requirements file
            result = self._check_requirements_syntax(tmp_requirements_path)
            
            # Clean up
            os.unlink(tmp_requirements_path)
            
            return result
            
        except Exception as e:
            self.log_error(f"Requirements verification failed: {e}")
            return VerificationResult(
                status=VerificationStatus.FAILED,
                confidence_score=0.0,
                verification_method="requirements_syntax_check",
                test_output=f"Verification error: {str(e)}"
            )
    
    def _check_requirements_syntax(self, requirements_path: str) -> VerificationResult:
        """Check if requirements.txt has valid syntax."""
        
        try:
            # Use pip to check if requirements are parseable
            cmd = ["python", "-m", "pip", "install", "--dry-run", "-r", requirements_path]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                return VerificationResult(
                    status=VerificationStatus.PASSED,
                    confidence_score=0.8,
                    verification_method="pip_dry_run",
                    test_output="Requirements syntax is valid"
                )
            else:
                return VerificationResult(
                    status=VerificationStatus.FAILED,
                    confidence_score=0.9,
                    verification_method="pip_dry_run",
                    test_output=f"pip dry-run failed: {result.stderr}"
                )
                
        except subprocess.TimeoutExpired:
            return VerificationResult(
                status=VerificationStatus.INCONCLUSIVE,
                confidence_score=0.3,
                verification_method="pip_dry_run",
                test_output="Verification timed out"
            )
        except Exception as e:
            return VerificationResult(
                status=VerificationStatus.INCONCLUSIVE,
                confidence_score=0.2,
                verification_method="pip_dry_run",
                test_output=f"Verification error: {str(e)}"
            )
    
    def _run_tests(self) -> VerificationResult:
        """Run project tests to verify fix (future enhancement)."""
        
        # This would be implemented to run pytest or other test frameworks
        # For now, return inconclusive
        
        return VerificationResult(
            status=VerificationStatus.INCONCLUSIVE,
            confidence_score=0.5,
            verification_method="test_execution",
            test_output="Test execution not implemented in MVP"
        )