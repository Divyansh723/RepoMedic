"""Fixer Agent - Applies patches using LLM-powered code generation."""

import os
import re
import glob
from typing import List, Optional
from ..models import FixPlan, Patch, FileChange, StrategyType
from .base import BaseAgent


class FixerAgent(BaseAgent):
    """Applies patches to resolve dependency issues using LLM for code changes."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.repo_path = "."
    
    def process(self, fix_plan: FixPlan) -> Optional[Patch]:
        """Apply fix plan and generate patch using LLM when needed."""
        self.log(f"Applying {fix_plan.strategy_type.value} fix for {fix_plan.target_dependency}...")
        
        if fix_plan.strategy_type in [StrategyType.UPGRADE, StrategyType.DOWNGRADE]:
            return self._apply_version_change(fix_plan)
        elif fix_plan.strategy_type == StrategyType.PIN_VERSION:
            return self._apply_version_pin(fix_plan)
        elif fix_plan.strategy_type == StrategyType.CODE_CHANGE:
            return self._apply_llm_code_change(fix_plan)
        else:
            self.log_error(f"Unknown strategy type: {fix_plan.strategy_type}")
            return None
    
    def _apply_llm_code_change(self, fix_plan: FixPlan) -> Optional[Patch]:
        """Use LLM to generate code changes for API compatibility."""
        
        # Skip LLM code generation in no-llm mode
        if self._is_no_llm_mode():
            self.log("Skipping LLM code generation (no-llm mode), creating manual fix documentation")
            return self._create_manual_fix_patch(fix_plan)
        
        self.log_llm_call("code change generation")
        
        # Find Python files that might need changes
        python_files = self._find_relevant_python_files(fix_plan.target_dependency)
        
        if not python_files:
            self.log_warning(f"No Python files found that might use {fix_plan.target_dependency}")
            return self._create_manual_fix_patch(fix_plan)
        
        file_changes = []
        
        for file_path in python_files[:5]:  # Limit to 5 files to avoid too many LLM calls
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    original_content = f.read()
                
                # Check if file actually uses the dependency
                if not self._file_uses_dependency(original_content, fix_plan.target_dependency):
                    continue
                
                # Generate fix using LLM
                modified_content = self._generate_code_fix(
                    original_content, 
                    file_path, 
                    fix_plan
                )
                
                if modified_content and modified_content != original_content:
                    file_change = FileChange(
                        file_path=file_path,
                        original_content=original_content,
                        modified_content=modified_content,
                        change_type="source_code"
                    )
                    file_changes.append(file_change)
                    
            except Exception as e:
                self.log_warning(f"Failed to process {file_path}: {e}")
                continue
        
        if not file_changes:
            self.log_warning("No code changes generated, creating manual fix documentation")
            return self._create_manual_fix_patch(fix_plan)
        
        # Generate combined diff
        diff_parts = []
        for change in file_changes:
            diff_parts.append(self._generate_diff(
                change.original_content, 
                change.modified_content, 
                change.file_path
            ))
        
        return Patch(
            file_changes=file_changes,
            summary=f"LLM-generated code fixes for {fix_plan.target_dependency}",
            diff="\n\n".join(diff_parts)
        )
    
    def _find_relevant_python_files(self, dependency_name: str) -> List[str]:
        """Find Python files that might use the dependency."""
        python_files = []
        
        # Search for .py files in common locations
        search_patterns = [
            "*.py",
            "src/**/*.py", 
            "lib/**/*.py",
            "app/**/*.py",
            "tests/**/*.py"
        ]
        
        for pattern in search_patterns:
            files = glob.glob(os.path.join(self.repo_path, pattern), recursive=True)
            python_files.extend(files)
        
        # Remove duplicates and filter
        unique_files = list(set(python_files))
        
        # Prioritize files that likely import the dependency
        relevant_files = []
        for file_path in unique_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if self._file_uses_dependency(content, dependency_name):
                        relevant_files.append(file_path)
            except Exception:
                continue
        
        return relevant_files
    
    def _file_uses_dependency(self, content: str, dependency_name: str) -> bool:
        """Check if file content uses the specified dependency."""
        # Look for import statements
        import_patterns = [
            f"import {dependency_name}",
            f"from {dependency_name}",
            f"import {dependency_name.replace('-', '_')}",
            f"from {dependency_name.replace('-', '_')}"
        ]
        
        for pattern in import_patterns:
            if pattern in content:
                return True
        
        return False
    
    def _generate_code_fix(
        self, 
        original_content: str, 
        file_path: str, 
        fix_plan: FixPlan
    ) -> Optional[str]:
        """Generate code fix using LLM."""
        
        system_prompt = f"""You are an expert Python developer specializing in dependency migration and API compatibility fixes.

Your task is to update Python code to resolve dependency issues while:
1. Making minimal, targeted changes only
2. Preserving existing functionality
3. Following Python best practices
4. Maintaining code readability
5. Adding comments explaining changes when needed

Focus on:
- Updating deprecated API calls
- Fixing import statements
- Adapting to new function signatures
- Handling breaking changes conservatively

The dependency issue: {fix_plan.rationale}

Return ONLY the modified Python code. Do not include explanations or markdown formatting."""

        user_prompt = f"""Fix the dependency issues in this Python file ({file_path}):

```python
{original_content}
```

The issue is with dependency: {fix_plan.target_dependency}
Problem: {fix_plan.rationale}

Please provide the corrected code that resolves the dependency issue."""

        try:
            response = self.llm_service.generate_response(
                system_prompt, 
                user_prompt,
                temperature=0.1,  # Low temperature for consistent code generation
                max_tokens=4000
            )
            
            # Clean up the response (remove markdown formatting if present)
            cleaned_response = self._clean_code_response(response)
            
            return cleaned_response
            
        except Exception as e:
            self.log_error(f"LLM code generation failed for {file_path}: {e}")
            return None
    
    def _clean_code_response(self, response: str) -> str:
        """Clean up LLM response to extract just the code."""
        # Remove markdown code blocks if present
        if "```python" in response:
            # Extract content between ```python and ```
            start = response.find("```python") + 9
            end = response.find("```", start)
            if end != -1:
                response = response[start:end].strip()
        elif "```" in response:
            # Extract content between ``` blocks
            start = response.find("```") + 3
            end = response.find("```", start)
            if end != -1:
                response = response[start:end].strip()
        
        return response.strip()
    
    def _create_manual_fix_patch(self, fix_plan: FixPlan) -> Patch:
        """Create a patch that documents manual fixes needed."""
        manual_fix_content = f"""# Manual Fix Required for {fix_plan.target_dependency}

## Issue
{fix_plan.rationale}

## Recommended Actions

### 1. Code Changes Needed
- Review all imports of `{fix_plan.target_dependency}`
- Update deprecated API calls
- Check for breaking changes in the dependency's changelog
- Test all functionality that uses this dependency

### 2. Common Migration Patterns
- Update import statements if package structure changed
- Replace deprecated functions with recommended alternatives
- Update function signatures if parameters changed
- Handle new exceptions or error types

### 3. Testing
- Run your test suite after making changes
- Test edge cases and error handling
- Verify backward compatibility if needed

### 4. Resources
- Check the dependency's migration guide or changelog
- Look for official documentation on API changes
- Search for community examples of similar migrations

## Risk Level: {fix_plan.risk_level.value.upper()}

This fix requires manual code review and testing due to the complexity of the changes needed.
"""

        placeholder_change = FileChange(
            file_path="MANUAL_FIX_REQUIRED.md",
            original_content="",
            modified_content=manual_fix_content,
            change_type="documentation"
        )
        
        return Patch(
            file_changes=[placeholder_change],
            summary=f"Manual code fix required for {fix_plan.target_dependency}",
            diff="# Manual intervention required - see MANUAL_FIX_REQUIRED.md"
        )
    
    
    def _apply_version_change(self, fix_plan: FixPlan) -> Optional[Patch]:
        """Apply version upgrade or downgrade."""
        requirements_path = os.path.join(self.repo_path, "requirements.txt")
        
        if not os.path.exists(requirements_path):
            self.log_error("requirements.txt not found")
            return None
        
        try:
            with open(requirements_path, 'r') as f:
                original_content = f.read()
            
            modified_content = self._update_requirements(
                original_content, 
                fix_plan.target_dependency, 
                fix_plan.to_version
            )
            
            if modified_content == original_content:
                self.log_warning("No changes made to requirements.txt")
                return None
            
            file_change = FileChange(
                file_path="requirements.txt",
                original_content=original_content,
                modified_content=modified_content,
                change_type="requirements"
            )
            
            diff = self._generate_diff(original_content, modified_content, "requirements.txt")
            
            return Patch(
                file_changes=[file_change],
                summary=f"{fix_plan.strategy_type.value.title()} {fix_plan.target_dependency} to {fix_plan.to_version}",
                diff=diff
            )
            
        except Exception as e:
            self.log_error(f"Failed to apply version change: {e}")
            return None
    
    def _apply_version_pin(self, fix_plan: FixPlan) -> Optional[Patch]:
        """Apply version pinning."""
        # Similar to version change but with exact pinning
        return self._apply_version_change(fix_plan)
    
    def _update_requirements(
        self, 
        content: str, 
        dependency: str, 
        new_version: Optional[str]
    ) -> str:
        """Update dependency version in requirements.txt content."""
        
        lines = content.split('\n')
        updated_lines = []
        dependency_found = False
        
        for line in lines:
            stripped = line.strip()
            
            # Skip comments and empty lines
            if not stripped or stripped.startswith('#'):
                updated_lines.append(line)
                continue
            
            # Check if this line contains our target dependency
            if self._line_contains_dependency(stripped, dependency):
                if new_version and new_version != "latest":
                    # Update to specific version
                    new_line = f"{dependency}=={new_version}"
                    updated_lines.append(new_line)
                    self.log_success(f"Updated {dependency} to {new_version}")
                else:
                    # Add without version constraint for "latest"
                    updated_lines.append(dependency)
                    self.log_success(f"Added {dependency} without version constraint")
                dependency_found = True
            else:
                updated_lines.append(line)
        
        # If dependency wasn't found, add it
        if not dependency_found:
            if new_version and new_version != "latest":
                updated_lines.append(f"{dependency}=={new_version}")
            else:
                updated_lines.append(dependency)
            self.log_success(f"Added new dependency: {dependency}")
        
        return '\n'.join(updated_lines)
    
    def _line_contains_dependency(self, line: str, dependency: str) -> bool:
        """Check if a requirements line contains the specified dependency."""
        
        # Handle various requirement formats:
        # package==1.0.0
        # package>=1.0.0
        # package[extra]==1.0.0
        # git+https://...#egg=package
        
        # Simple case: exact match at start
        if line.startswith(dependency):
            next_char_idx = len(dependency)
            if next_char_idx >= len(line):
                return True
            next_char = line[next_char_idx]
            return next_char in ['=', '>', '<', '!', '[', ' ', '\t']
        
        # Handle git URLs with egg names
        if '#egg=' in line:
            egg_match = re.search(r'#egg=([^&\s]+)', line)
            if egg_match:
                egg_name = egg_match.group(1)
                return egg_name == dependency
        
        return False
    
    def _generate_diff(self, original: str, modified: str, filename: str) -> str:
        """Generate a simple diff representation."""
        
        original_lines = original.split('\n')
        modified_lines = modified.split('\n')
        
        diff_lines = [f"--- {filename}"]
        diff_lines.append(f"+++ {filename}")
        
        # Simple line-by-line diff
        max_lines = max(len(original_lines), len(modified_lines))
        
        for i in range(max_lines):
            orig_line = original_lines[i] if i < len(original_lines) else ""
            mod_line = modified_lines[i] if i < len(modified_lines) else ""
            
            if orig_line != mod_line:
                if orig_line:
                    diff_lines.append(f"- {orig_line}")
                if mod_line:
                    diff_lines.append(f"+ {mod_line}")
        
        return '\n'.join(diff_lines)