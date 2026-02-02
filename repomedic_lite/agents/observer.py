"""Observer Agent - Detects dependency failures from CI logs using LLM analysis."""

import re
import json
from typing import List, Optional
from ..models import FailureSignal, FailureType
from ..llm_service import JSONResponseValidator
from .base import BaseAgent


class ObserverAgent(BaseAgent):
    """Detects dependency-related failures from CI logs using both regex and LLM analysis."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.json_validator = JSONResponseValidator()
    
    # Regex patterns for common dependency failure types (fallback)
    PATTERNS = {
        FailureType.VERSION_CONFLICT: [
            r"ERROR: .* has requirement (.*?)(>=|<=|==|!=|>|<)(.*?), but you have (.*?) (.*?) which is incompatible",
            r"VersionConflict: \((.*?) (.*?), Requirement.parse\('(.*?)'\)\)",
            r"Could not find a version that satisfies the requirement (.*?)(>=|<=|==|!=|>|<)(.*?)",
        ],
        FailureType.IMPORT_ERROR: [
            r"ImportError: No module named '(.*?)'",
            r"ModuleNotFoundError: No module named '(.*?)'",
            r"ImportError: cannot import name '(.*?)' from '(.*?)'",
        ],
        FailureType.DEPRECATED_API: [
            r"DeprecationWarning: (.*?) is deprecated",
            r"FutureWarning: (.*?) is deprecated",
            r"(.*?) is deprecated and will be removed",
        ],
        FailureType.MISSING_DEPENDENCY: [
            r"No module named '(.*?)'",
            r"Package '(.*?)' not found",
        ]
    }
    
    def process(self, ci_log: str) -> List[FailureSignal]:
        """Parse CI log and extract dependency failure signals using LLM analysis."""
        self.log("Analyzing CI log for dependency failures...")
        
        # First try regex-based detection (fast)
        regex_failures = self._regex_detection(ci_log)
        
        # Then use LLM for comprehensive analysis (only if not in no-llm mode)
        llm_failures = []
        if not self._is_no_llm_mode():
            llm_failures = self._llm_detection(ci_log)
        
        # Combine and deduplicate results
        all_failures = self._merge_failures(regex_failures, llm_failures)
        
        if not all_failures:
            self.log_warning("No dependency failures detected in CI log")
        else:
            self.log_success(f"Found {len(all_failures)} dependency failure(s)")
            
        return all_failures
    
    def _regex_detection(self, ci_log: str) -> List[FailureSignal]:
        """Regex-based detection (existing logic)."""
        failures = []
        lines = ci_log.split('\n')
        
        for line_num, line in enumerate(lines, 1):
            line = line.strip()
            if not line:
                continue
                
            # Check each failure type pattern
            for failure_type, patterns in self.PATTERNS.items():
                for pattern in patterns:
                    match = re.search(pattern, line, re.IGNORECASE)
                    if match:
                        failure = self._extract_failure_signal(
                            failure_type, match, line, line_num
                        )
                        if failure:
                            failures.append(failure)
        
        return failures
    
    def _llm_detection(self, ci_log: str) -> List[FailureSignal]:
        """LLM-based detection for comprehensive analysis."""
        self.log_llm_call("dependency failure detection")
        
        system_prompt = """You are an expert CI/CD and Python dependency analyst. Your task is to analyze CI logs and identify ALL dependency-related failures.

Look for these types of issues:
1. Version conflicts between packages
2. Import errors and missing modules
3. Deprecated API usage warnings
4. Missing dependencies
5. Incompatible package versions
6. Build failures due to dependency issues

For each failure found, extract:
- dependency_name: The package name involved
- installed_version: Current version (if mentioned)
- required_version: Required version (if mentioned)  
- error_type: One of [version_conflict, import_error, deprecated_api, missing_dependency]
- error_message: The actual error text
- line_number: Line number in log (if identifiable)

Return results as a JSON array of objects with these fields. If no dependency issues found, return empty array []."""

        user_prompt = f"""Analyze this CI log for dependency-related failures:

```
{ci_log}
```

Return JSON array of dependency failures found."""

        try:
            response = self.llm_service.generate_response(system_prompt, user_prompt)
            
            # Use JSON validator to parse response
            failures_data = self.json_validator.validate_and_extract(response)
            
            # Ensure we have a list
            if not isinstance(failures_data, list):
                self.log_warning("LLM returned non-array response, falling back to regex detection")
                return []
            
            failures = []
            for failure_data in failures_data:
                try:
                    failure = FailureSignal(
                        dependency_name=failure_data.get("dependency_name", "unknown"),
                        installed_version=failure_data.get("installed_version"),
                        required_version=failure_data.get("required_version"),
                        error_type=FailureType(failure_data.get("error_type", "import_error")),
                        error_message=failure_data.get("error_message", ""),
                        line_number=failure_data.get("line_number")
                    )
                    failures.append(failure)
                except Exception as e:
                    self.log_warning(f"Failed to parse LLM failure result: {e}")
            
            return failures
            
        except Exception as e:
            self.log_warning(f"LLM detection failed: {e}")
            return []
    
    def _merge_failures(
        self, 
        regex_failures: List[FailureSignal], 
        llm_failures: List[FailureSignal]
    ) -> List[FailureSignal]:
        """Merge and deduplicate failures from different detection methods."""
        
        # Use regex failures as base (they're more reliable for known patterns)
        merged = list(regex_failures)
        
        # Add LLM failures that aren't already detected
        for llm_failure in llm_failures:
            is_duplicate = False
            for existing in merged:
                if (existing.dependency_name == llm_failure.dependency_name and 
                    existing.error_type == llm_failure.error_type):
                    is_duplicate = True
                    break
            
            if not is_duplicate:
                merged.append(llm_failure)
        
        return merged
    
    def _extract_failure_signal(
        self, 
        failure_type: FailureType, 
        match: re.Match, 
        line: str, 
        line_num: int
    ) -> Optional[FailureSignal]:
        """Extract structured failure signal from regex match."""
        
        try:
            if failure_type == FailureType.VERSION_CONFLICT:
                # Handle version conflict patterns
                groups = match.groups()
                if len(groups) >= 3:
                    dependency_name = groups[0].strip()
                    required_version = groups[2].strip() if len(groups) > 2 else None
                    installed_version = groups[4].strip() if len(groups) > 4 else None
                    
                    return FailureSignal(
                        dependency_name=dependency_name,
                        installed_version=installed_version,
                        required_version=required_version,
                        error_type=failure_type,
                        error_message=line,
                        line_number=line_num
                    )
            
            elif failure_type == FailureType.IMPORT_ERROR:
                dependency_name = match.group(1).strip()
                return FailureSignal(
                    dependency_name=dependency_name,
                    error_type=failure_type,
                    error_message=line,
                    line_number=line_num
                )
            
            elif failure_type == FailureType.DEPRECATED_API:
                # Extract the deprecated component
                deprecated_item = match.group(1).strip() if match.groups() else "unknown"
                return FailureSignal(
                    dependency_name=deprecated_item,
                    error_type=failure_type,
                    error_message=line,
                    line_number=line_num
                )
            
            elif failure_type == FailureType.MISSING_DEPENDENCY:
                dependency_name = match.group(1).strip()
                return FailureSignal(
                    dependency_name=dependency_name,
                    error_type=failure_type,
                    error_message=line,
                    line_number=line_num
                )
                
        except (IndexError, AttributeError) as e:
            self.log_warning(f"Failed to parse failure signal: {e}")
            
        return None