"""Planner Agent - Selects optimal fix strategies using LLM analysis."""

import os
import json
from typing import Optional, List
from packaging import version
from ..models import (
    FailureSignal, Diagnosis, FixPlan, StrategyType, 
    RiskLevel, FailureType
)
from .base import BaseAgent


class PlannerAgent(BaseAgent):
    """Selects optimal fix strategies for dependency failures using LLM-powered planning."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.repo_path = "."  # Current directory by default
    
    def process(
        self, 
        failure_signal: FailureSignal, 
        diagnosis: Diagnosis
    ) -> Optional[FixPlan]:
        """Generate fix plan using LLM-powered strategic planning."""
        self.log(f"Planning fix for {failure_signal.dependency_name}...")
        
        # Get current repository context
        repo_context = self._get_repository_context()
        
        # Use LLM for intelligent fix planning (only if not in no-llm mode)
        llm_plan = None
        if not self._is_no_llm_mode():
            llm_plan = self._llm_planning(failure_signal, diagnosis, repo_context)
        
        # Fallback to rule-based planning if LLM fails or is disabled
        if not llm_plan:
            if self._is_no_llm_mode():
                self.log("Using rule-based planning (no-llm mode)")
            else:
                self.log_warning("LLM planning failed, using rule-based fallback")
            return self._rule_based_planning(failure_signal, diagnosis)
        
        return llm_plan
    
    def _get_repository_context(self) -> dict:
        """Get context about the current repository."""
        context = {
            "has_requirements_txt": os.path.exists(os.path.join(self.repo_path, "requirements.txt")),
            "has_setup_py": os.path.exists(os.path.join(self.repo_path, "setup.py")),
            "has_pyproject_toml": os.path.exists(os.path.join(self.repo_path, "pyproject.toml")),
            "requirements_content": "",
            "dependency_count": 0
        }
        
        # Read requirements.txt if it exists
        requirements_path = os.path.join(self.repo_path, "requirements.txt")
        if context["has_requirements_txt"]:
            try:
                with open(requirements_path, 'r') as f:
                    context["requirements_content"] = f.read()
                    # Count non-comment, non-empty lines
                    lines = [line.strip() for line in context["requirements_content"].split('\n')]
                    context["dependency_count"] = len([line for line in lines if line and not line.startswith('#')])
            except Exception:
                pass
        
        return context
    
    def _llm_planning(
        self, 
        signal: FailureSignal, 
        diagnosis: Diagnosis, 
        repo_context: dict
    ) -> Optional[FixPlan]:
        """Use LLM to generate intelligent fix plan."""
        self.log_llm_call("fix strategy planning")
        
        system_prompt = """You are an expert Python dependency management strategist. Your task is to analyze dependency failures and recommend the optimal fix strategy.

Available strategies:
1. UPGRADE - Update dependency to newer version
2. DOWNGRADE - Revert dependency to older version  
3. PIN_VERSION - Pin to specific compatible version
4. CODE_CHANGE - Modify code to work with current dependency version

Consider these factors:
- Ecosystem compatibility and breaking changes
- Risk levels (LOW/MEDIUM/HIGH) based on change scope
- Impact on other dependencies
- Backward compatibility
- Security implications
- Development vs production environments

Provide your recommendation as JSON with these fields:
- strategy_type: One of [upgrade, downgrade, pin_version, code_change]
- target_dependency: Package name
- from_version: Current version (if known)
- to_version: Target version (if applicable)
- rationale: Detailed explanation of why this strategy is optimal
- risk_level: One of [low, medium, high]
- estimated_impact: Brief description of expected impact

Be conservative and prioritize stability over latest features."""

        failure_context = f"""
Dependency Failure Analysis:
- Package: {signal.dependency_name}
- Error Type: {signal.error_type.value}
- Current Version: {signal.installed_version or 'Unknown'}
- Required Version: {signal.required_version or 'Unknown'}
- Error Message: {signal.error_message}

Root Cause Diagnosis:
{diagnosis.root_cause_explanation}

Repository Context:
- Has requirements.txt: {repo_context['has_requirements_txt']}
- Total dependencies: {repo_context['dependency_count']}
- Requirements content:
{repo_context['requirements_content'][:500]}...
"""

        user_prompt = f"""Analyze this dependency failure and recommend the optimal fix strategy:

{failure_context}

Provide your recommendation as JSON with the required fields. Consider the repository context and prioritize stability."""

        try:
            response = self.llm_service.generate_response(system_prompt, user_prompt)
            
            # Parse JSON response
            plan_data = json.loads(response)
            
            # Validate and create FixPlan
            strategy_type = StrategyType(plan_data.get("strategy_type", "upgrade"))
            risk_level = RiskLevel(plan_data.get("risk_level", "medium"))
            
            return FixPlan(
                strategy_type=strategy_type,
                target_dependency=plan_data.get("target_dependency", signal.dependency_name),
                from_version=plan_data.get("from_version", signal.installed_version),
                to_version=plan_data.get("to_version"),
                rationale=plan_data.get("rationale", "LLM-generated fix strategy"),
                risk_level=risk_level,
                estimated_impact=plan_data.get("estimated_impact", "Impact assessment pending")
            )
            
        except json.JSONDecodeError:
            self.log_warning("LLM returned invalid JSON for fix planning")
            return None
        except Exception as e:
            self.log_error(f"LLM planning failed: {e}")
            return None
    
    def _rule_based_planning(
        self, 
        failure_signal: FailureSignal, 
        diagnosis: Diagnosis
    ) -> Optional[FixPlan]:
        """Fallback rule-based planning (original logic)."""
        if diagnosis.failure_class == FailureType.VERSION_CONFLICT:
            return self._plan_version_conflict_fix(failure_signal, diagnosis)
        elif diagnosis.failure_class == FailureType.IMPORT_ERROR:
            return self._plan_import_error_fix(failure_signal, diagnosis)
        elif diagnosis.failure_class == FailureType.DEPRECATED_API:
            return self._plan_deprecated_api_fix(failure_signal, diagnosis)
        elif diagnosis.failure_class == FailureType.MISSING_DEPENDENCY:
            return self._plan_missing_dependency_fix(failure_signal, diagnosis)
        else:
            self.log_warning(f"No fix strategy for {diagnosis.failure_class}")
            return None
    
    def _plan_version_conflict_fix(
        self, 
        signal: FailureSignal, 
        diagnosis: Diagnosis
    ) -> Optional[FixPlan]:
        """Plan fix for version conflicts."""
        
        if not signal.installed_version or not signal.required_version:
            self.log_warning("Insufficient version information for planning")
            return None
        
        try:
            installed = version.parse(signal.installed_version)
            required = version.parse(signal.required_version)
            
            # Strategy 1: Try to upgrade to required version
            if installed < required:
                return FixPlan(
                    strategy_type=StrategyType.UPGRADE,
                    target_dependency=signal.dependency_name,
                    from_version=signal.installed_version,
                    to_version=signal.required_version,
                    rationale=(
                        f"Upgrade {signal.dependency_name} from "
                        f"{signal.installed_version} to {signal.required_version} "
                        f"to meet requirement constraints."
                    ),
                    risk_level=self._assess_upgrade_risk(installed, required),
                    estimated_impact="Low - version upgrade within compatibility range"
                )
            
            # Strategy 2: Consider downgrade if newer version breaks compatibility
            elif installed > required:
                # Check if downgrade is safe
                if self._is_downgrade_safe(signal.dependency_name, signal.required_version):
                    return FixPlan(
                        strategy_type=StrategyType.DOWNGRADE,
                        target_dependency=signal.dependency_name,
                        from_version=signal.installed_version,
                        to_version=signal.required_version,
                        rationale=(
                            f"Downgrade {signal.dependency_name} from "
                            f"{signal.installed_version} to {signal.required_version} "
                            f"to resolve compatibility issues."
                        ),
                        risk_level=RiskLevel.MEDIUM,
                        estimated_impact="Medium - downgrade may remove features"
                    )
                else:
                    # Suggest code changes instead
                    return FixPlan(
                        strategy_type=StrategyType.CODE_CHANGE,
                        target_dependency=signal.dependency_name,
                        from_version=signal.installed_version,
                        to_version=None,
                        rationale=(
                            f"Update code to be compatible with "
                            f"{signal.dependency_name} {signal.installed_version}. "
                            f"Downgrade not recommended due to ecosystem dependencies."
                        ),
                        risk_level=RiskLevel.LOW,
                        estimated_impact="Low - code adaptation to newer API"
                    )
        
        except Exception as e:
            self.log_error(f"Version parsing failed: {e}")
            return None
        
        return None
    
    def _plan_import_error_fix(
        self, 
        signal: FailureSignal, 
        diagnosis: Diagnosis
    ) -> FixPlan:
        """Plan fix for import errors."""
        return FixPlan(
            strategy_type=StrategyType.UPGRADE,
            target_dependency=signal.dependency_name,
            from_version=None,
            to_version="latest",
            rationale=(
                f"Install or update {signal.dependency_name} to resolve import error. "
                f"Package may be missing from requirements or needs reinstallation."
            ),
            risk_level=RiskLevel.LOW,
            estimated_impact="Low - adding missing dependency"
        )
    
    def _plan_deprecated_api_fix(
        self, 
        signal: FailureSignal, 
        diagnosis: Diagnosis
    ) -> FixPlan:
        """Plan fix for deprecated API usage."""
        return FixPlan(
            strategy_type=StrategyType.CODE_CHANGE,
            target_dependency=signal.dependency_name,
            from_version=None,
            to_version=None,
            rationale=(
                f"Update code to use non-deprecated API for {signal.dependency_name}. "
                f"Replace deprecated functionality with recommended alternatives."
            ),
            risk_level=RiskLevel.LOW,
            estimated_impact="Low - API modernization"
        )
    
    def _plan_missing_dependency_fix(
        self, 
        signal: FailureSignal, 
        diagnosis: Diagnosis
    ) -> FixPlan:
        """Plan fix for missing dependencies."""
        return FixPlan(
            strategy_type=StrategyType.UPGRADE,
            target_dependency=signal.dependency_name,
            from_version=None,
            to_version="latest",
            rationale=(
                f"Add {signal.dependency_name} to requirements.txt. "
                f"Package is required but not specified in dependencies."
            ),
            risk_level=RiskLevel.LOW,
            estimated_impact="Low - adding explicit dependency"
        )
    
    def _assess_upgrade_risk(
        self, 
        current: version.Version, 
        target: version.Version
    ) -> RiskLevel:
        """Assess risk level of version upgrade."""
        
        # Major version change = high risk
        if target.major > current.major:
            return RiskLevel.HIGH
        
        # Minor version change = medium risk
        elif target.minor > current.minor:
            return RiskLevel.MEDIUM
        
        # Patch version change = low risk
        else:
            return RiskLevel.LOW
    
    def _is_downgrade_safe(self, dependency: str, target_version: str) -> bool:
        """Check if downgrading a dependency is safe."""
        
        # Read requirements.txt to check for other dependencies
        requirements_path = os.path.join(self.repo_path, "requirements.txt")
        
        if not os.path.exists(requirements_path):
            return True  # No constraints to check
        
        try:
            with open(requirements_path, 'r') as f:
                requirements = f.read()
            
            # Simple heuristic: if many dependencies, downgrade is riskier
            dependency_count = len([line for line in requirements.split('\n') 
                                 if line.strip() and not line.startswith('#')])
            
            # More than 10 dependencies = higher risk for downgrades
            return dependency_count <= 10
            
        except Exception:
            return True  # Default to safe if we can't read requirements