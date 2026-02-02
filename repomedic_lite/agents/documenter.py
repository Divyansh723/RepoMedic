"""Documenter Agent - Generates PR-style documentation for fixes."""

from datetime import datetime
from ..models import (
    FailureSignal, Diagnosis, FixPlan, Patch, 
    VerificationResult, ProcessingResult
)
from .base import BaseAgent


class DocumenterAgent(BaseAgent):
    """Generates PR-style documentation for fixes."""
    
    def process(self, processing_result: ProcessingResult) -> str:
        """Generate comprehensive PR documentation."""
        self.log("Generating PR documentation...")
        
        doc_sections = []
        
        # Title and summary
        doc_sections.append(self._generate_title(processing_result))
        doc_sections.append(self._generate_summary(processing_result))
        
        # Problem description
        doc_sections.append(self._generate_problem_section(processing_result))
        
        # Root cause analysis
        doc_sections.append(self._generate_diagnosis_section(processing_result))
        
        # Solution description
        doc_sections.append(self._generate_solution_section(processing_result))
        
        # Changes made
        doc_sections.append(self._generate_changes_section(processing_result))
        
        # Verification results
        doc_sections.append(self._generate_verification_section(processing_result))
        
        # Risk assessment
        doc_sections.append(self._generate_risk_section(processing_result))
        
        # Footer
        doc_sections.append(self._generate_footer(processing_result))
        
        documentation = "\n\n".join(doc_sections)
        
        self.log_success("PR documentation generated")
        return documentation
    
    def _generate_title(self, result: ProcessingResult) -> str:
        """Generate PR title."""
        dependency = result.failure_signal.dependency_name
        strategy = result.fix_plan.strategy_type.value.replace('_', ' ').title()
        
        return f"# 🔧 {strategy} {dependency} - Dependency Fix"
    
    def _generate_summary(self, result: ProcessingResult) -> str:
        """Generate executive summary."""
        return f"""## Summary
        
**Automated dependency fix applied by RepoMedic Lite**

- **Issue**: {result.failure_signal.error_type.value.replace('_', ' ').title()}
- **Dependency**: `{result.failure_signal.dependency_name}`
- **Fix Strategy**: {result.fix_plan.strategy_type.value.replace('_', ' ').title()}
- **Status**: {'✅ Verified' if result.verification.status.value == 'passed' else '⚠️ Needs Review'}
- **Risk Level**: {result.fix_plan.risk_level.value.upper()}"""
    
    def _generate_problem_section(self, result: ProcessingResult) -> str:
        """Generate problem description section."""
        signal = result.failure_signal
        
        section = "## 🐛 Problem Description\n\n"
        section += f"**Error Type**: {signal.error_type.value.replace('_', ' ').title()}\n\n"
        
        if signal.error_message:
            section += f"**Error Message**:\n```\n{signal.error_message}\n```\n\n"
        
        if signal.installed_version and signal.required_version:
            section += f"**Version Conflict**:\n"
            section += f"- Installed: `{signal.installed_version}`\n"
            section += f"- Required: `{signal.required_version}`\n\n"
        
        if signal.line_number:
            section += f"**Location**: Line {signal.line_number}\n\n"
        
        return section
    
    def _generate_diagnosis_section(self, result: ProcessingResult) -> str:
        """Generate root cause analysis section."""
        diagnosis = result.diagnosis
        
        section = "## 🔍 Root Cause Analysis\n\n"
        section += f"{diagnosis.root_cause_explanation}\n\n"
        section += f"**Confidence**: {diagnosis.confidence_score:.1%}\n\n"
        
        if len(diagnosis.affected_dependencies) > 1:
            section += "**Affected Dependencies**:\n"
            for dep in diagnosis.affected_dependencies:
                section += f"- `{dep}`\n"
            section += "\n"
        
        return section
    
    def _generate_solution_section(self, result: ProcessingResult) -> str:
        """Generate solution description section."""
        plan = result.fix_plan
        
        section = "## 💡 Solution\n\n"
        section += f"**Strategy**: {plan.strategy_type.value.replace('_', ' ').title()}\n\n"
        section += f"**Rationale**: {plan.rationale}\n\n"
        
        if plan.from_version and plan.to_version:
            section += f"**Version Change**: `{plan.from_version}` → `{plan.to_version}`\n\n"
        elif plan.to_version:
            section += f"**Target Version**: `{plan.to_version}`\n\n"
        
        section += f"**Estimated Impact**: {plan.estimated_impact}\n\n"
        
        return section
    
    def _generate_changes_section(self, result: ProcessingResult) -> str:
        """Generate changes made section."""
        patch = result.patch
        
        section = "## 📝 Changes Made\n\n"
        section += f"**Summary**: {patch.summary}\n\n"
        
        if patch.file_changes:
            section += "**Files Modified**:\n"
            for change in patch.file_changes:
                section += f"- `{change.file_path}` ({change.change_type})\n"
            section += "\n"
        
        if patch.diff and not patch.diff.startswith("# Manual"):
            section += "**Diff**:\n```diff\n"
            section += patch.diff
            section += "\n```\n\n"
        
        return section
    
    def _generate_verification_section(self, result: ProcessingResult) -> str:
        """Generate verification results section."""
        verification = result.verification
        
        section = "## ✅ Verification\n\n"
        
        status_emoji = {
            "passed": "✅",
            "failed": "❌", 
            "inconclusive": "⚠️"
        }
        
        emoji = status_emoji.get(verification.status.value, "❓")
        section += f"**Status**: {emoji} {verification.status.value.title()}\n\n"
        section += f"**Confidence**: {verification.confidence_score:.1%}\n\n"
        section += f"**Method**: {verification.verification_method}\n\n"
        
        if verification.test_output:
            section += f"**Details**:\n```\n{verification.test_output}\n```\n\n"
        
        if verification.new_failures:
            section += "**New Issues Detected**:\n"
            for failure in verification.new_failures:
                section += f"- {failure}\n"
            section += "\n"
        
        return section
    
    def _generate_risk_section(self, result: ProcessingResult) -> str:
        """Generate risk assessment section."""
        plan = result.fix_plan
        
        section = "## ⚠️ Risk Assessment\n\n"
        section += f"**Risk Level**: {plan.risk_level.value.upper()}\n\n"
        
        risk_descriptions = {
            "low": "This change is considered low risk and should not affect other functionality.",
            "medium": "This change has medium risk. Review and test thoroughly before merging.",
            "high": "This change has high risk. Extensive testing and review required."
        }
        
        section += risk_descriptions.get(plan.risk_level.value, "Risk level unknown.")
        section += "\n\n"
        
        # Add recommendations based on risk level
        if plan.risk_level.value == "high":
            section += "**Recommendations**:\n"
            section += "- Run full test suite\n"
            section += "- Test in staging environment\n"
            section += "- Consider gradual rollout\n"
            section += "- Have rollback plan ready\n\n"
        elif plan.risk_level.value == "medium":
            section += "**Recommendations**:\n"
            section += "- Run relevant test suite\n"
            section += "- Manual testing of affected features\n\n"
        
        return section
    
    def _generate_footer(self, result: ProcessingResult) -> str:
        """Generate footer with metadata."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
        
        section = "---\n\n"
        section += "## 🤖 Automation Details\n\n"
        section += f"- **Generated by**: RepoMedic Lite v0.1.0\n"
        section += f"- **Timestamp**: {timestamp}\n"
        section += f"- **Processing Time**: {result.processing_time_seconds:.2f} seconds\n"
        section += f"- **Success**: {'Yes' if result.success else 'No'}\n\n"
        
        section += "*This fix was generated automatically. Please review before merging.*"
        
        return section