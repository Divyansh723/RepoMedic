"""Diagnoser Agent - Analyzes root causes of dependency failures using LLM."""

from typing import List
from packaging import version
from ..models import FailureSignal, Diagnosis, FailureType
from .base import BaseAgent


class DiagnoserAgent(BaseAgent):
    """Analyzes root causes of dependency failures using LLM-powered analysis."""
    
    def process(self, failure_signal: FailureSignal) -> Diagnosis:
        """Analyze failure signal and provide root cause diagnosis using LLM."""
        self.log(f"Diagnosing failure for {failure_signal.dependency_name}...")
        
        # Use LLM for comprehensive diagnosis (only if not in no-llm mode)
        llm_diagnosis = None
        if not self._is_no_llm_mode():
            llm_diagnosis = self._llm_diagnosis(failure_signal)
        
        # Fallback to rule-based diagnosis if LLM fails or is disabled
        if not llm_diagnosis:
            if self._is_no_llm_mode():
                self.log("Using rule-based diagnosis (no-llm mode)")
            else:
                self.log_warning("LLM diagnosis failed, using rule-based fallback")
            return self._rule_based_diagnosis(failure_signal)
        
        return llm_diagnosis
    
    def _llm_diagnosis(self, signal: FailureSignal) -> Diagnosis:
        """Use LLM to diagnose the dependency failure."""
        self.log_llm_call("root cause analysis")
        
        system_prompt = """You are an expert Python dependency and package management specialist. Your task is to analyze dependency failures and provide detailed root cause analysis.

For each failure, provide:
1. A clear explanation of what went wrong
2. The underlying cause (version incompatibility, breaking changes, missing deps, etc.)
3. Which packages are affected
4. A confidence score (0.0 to 1.0) based on available information

Be specific about:
- Version compatibility issues
- Breaking changes between versions
- Ecosystem dependencies and conflicts
- Common patterns in Python packaging

Focus on actionable insights that will help with fix planning."""

        failure_context = f"""
Dependency: {signal.dependency_name}
Error Type: {signal.error_type.value}
Error Message: {signal.error_message}
Installed Version: {signal.installed_version or 'Unknown'}
Required Version: {signal.required_version or 'Unknown'}
File Path: {signal.file_path or 'Unknown'}
Line Number: {signal.line_number or 'Unknown'}
"""

        user_prompt = f"""Analyze this dependency failure:

{failure_context}

Provide a detailed root cause analysis including:
1. What exactly went wrong
2. Why it happened (underlying cause)
3. Which packages are affected
4. Confidence level in your analysis (0.0-1.0)

Be specific and actionable in your explanation."""

        try:
            response = self.llm_service.generate_response(system_prompt, user_prompt)
            
            # Parse the LLM response to extract structured information
            # For now, use the full response as explanation
            # In production, you might want to use structured output
            
            confidence_score = self._extract_confidence_from_response(response)
            affected_deps = self._extract_affected_dependencies(response, signal.dependency_name)
            
            return Diagnosis(
                failure_class=signal.error_type,
                root_cause_explanation=response,
                affected_dependencies=affected_deps,
                confidence_score=confidence_score
            )
            
        except Exception as e:
            self.log_error(f"LLM diagnosis failed: {e}")
            return None
    
    def _extract_confidence_from_response(self, response: str) -> float:
        """Extract confidence score from LLM response."""
        # Look for confidence indicators in the response
        import re
        
        # Look for explicit confidence scores
        confidence_patterns = [
            r"confidence[:\s]+([0-9]*\.?[0-9]+)",
            r"([0-9]*\.?[0-9]+)\s*confidence",
            r"score[:\s]+([0-9]*\.?[0-9]+)"
        ]
        
        for pattern in confidence_patterns:
            match = re.search(pattern, response.lower())
            if match:
                try:
                    score = float(match.group(1))
                    return min(max(score, 0.0), 1.0)  # Clamp between 0 and 1
                except ValueError:
                    continue
        
        # Default confidence based on error type
        if "version conflict" in response.lower():
            return 0.9
        elif "import error" in response.lower():
            return 0.8
        elif "deprecated" in response.lower():
            return 0.7
        else:
            return 0.6
    
    def _extract_affected_dependencies(self, response: str, primary_dep: str) -> List[str]:
        """Extract affected dependencies from LLM response."""
        affected = [primary_dep]
        
        # Look for other package names mentioned in the response
        import re
        
        # Common Python package patterns
        package_patterns = [
            r"package[s]?\s+([a-zA-Z0-9_-]+)",
            r"dependency[s]?\s+([a-zA-Z0-9_-]+)",
            r"([a-zA-Z0-9_-]+)\s+package",
            r"([a-zA-Z0-9_-]+)\s+library"
        ]
        
        for pattern in package_patterns:
            matches = re.findall(pattern, response.lower())
            for match in matches:
                if match != primary_dep and len(match) > 2:  # Avoid short false positives
                    affected.append(match)
        
        return list(set(affected))  # Remove duplicates
    
    def _rule_based_diagnosis(self, signal: FailureSignal) -> Diagnosis:
        """Fallback rule-based diagnosis (original logic)."""
        if signal.error_type == FailureType.VERSION_CONFLICT:
            return self._diagnose_version_conflict(signal)
        elif signal.error_type == FailureType.IMPORT_ERROR:
            return self._diagnose_import_error(signal)
        elif signal.error_type == FailureType.DEPRECATED_API:
            return self._diagnose_deprecated_api(signal)
        elif signal.error_type == FailureType.MISSING_DEPENDENCY:
            return self._diagnose_missing_dependency(signal)
        else:
            return self._diagnose_unknown(signal)
    
    def _diagnose_version_conflict(self, signal: FailureSignal) -> Diagnosis:
        """Diagnose version conflict issues."""
        explanation_parts = [
            f"Version conflict detected for {signal.dependency_name}."
        ]
        
        if signal.installed_version and signal.required_version:
            try:
                installed = version.parse(signal.installed_version)
                required = version.parse(signal.required_version)
                
                if installed < required:
                    explanation_parts.append(
                        f"Installed version {signal.installed_version} is older than "
                        f"required version {signal.required_version}."
                    )
                elif installed > required:
                    explanation_parts.append(
                        f"Installed version {signal.installed_version} is newer than "
                        f"required version {signal.required_version}, suggesting a "
                        f"breaking change or incompatible API."
                    )
                    
                confidence = 0.9
            except Exception:
                explanation_parts.append(
                    f"Version comparison failed between {signal.installed_version} "
                    f"and {signal.required_version}."
                )
                confidence = 0.6
        else:
            explanation_parts.append("Version information incomplete.")
            confidence = 0.5
        
        explanation_parts.append(
            "This typically occurs when dependency updates introduce "
            "breaking changes or when version constraints are too strict."
        )
        
        return Diagnosis(
            failure_class=FailureType.VERSION_CONFLICT,
            root_cause_explanation=" ".join(explanation_parts),
            affected_dependencies=[signal.dependency_name],
            confidence_score=confidence
        )
    
    def _diagnose_import_error(self, signal: FailureSignal) -> Diagnosis:
        """Diagnose import error issues."""
        explanation = (
            f"Import error for {signal.dependency_name}. "
            f"This suggests the package is not installed, "
            f"not in the Python path, or has been renamed/moved "
            f"in a recent version update."
        )
        
        return Diagnosis(
            failure_class=FailureType.IMPORT_ERROR,
            root_cause_explanation=explanation,
            affected_dependencies=[signal.dependency_name],
            confidence_score=0.8
        )
    
    def _diagnose_deprecated_api(self, signal: FailureSignal) -> Diagnosis:
        """Diagnose deprecated API issues."""
        explanation = (
            f"Deprecated API usage detected: {signal.dependency_name}. "
            f"The code is using functionality that has been marked "
            f"for removal in future versions. This often happens "
            f"when dependencies are updated to newer major versions."
        )
        
        return Diagnosis(
            failure_class=FailureType.DEPRECATED_API,
            root_cause_explanation=explanation,
            affected_dependencies=[signal.dependency_name],
            confidence_score=0.7
        )
    
    def _diagnose_missing_dependency(self, signal: FailureSignal) -> Diagnosis:
        """Diagnose missing dependency issues."""
        explanation = (
            f"Missing dependency: {signal.dependency_name}. "
            f"The package is not installed or not listed in requirements. "
            f"This could be due to incomplete dependency specification "
            f"or a new transitive dependency requirement."
        )
        
        return Diagnosis(
            failure_class=FailureType.MISSING_DEPENDENCY,
            root_cause_explanation=explanation,
            affected_dependencies=[signal.dependency_name],
            confidence_score=0.9
        )
    
    def _diagnose_unknown(self, signal: FailureSignal) -> Diagnosis:
        """Diagnose unknown failure types."""
        explanation = (
            f"Unknown dependency issue with {signal.dependency_name}. "
            f"The failure pattern is not recognized by the current "
            f"diagnostic capabilities."
        )
        
        return Diagnosis(
            failure_class=signal.error_type,
            root_cause_explanation=explanation,
            affected_dependencies=[signal.dependency_name],
            confidence_score=0.3
        )