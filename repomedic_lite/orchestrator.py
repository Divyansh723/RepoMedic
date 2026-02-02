"""Main orchestrator for RepoMedic Lite agent pipeline."""

import time
from typing import List, Optional
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .models import ProcessingResult, FailureSignal
from .agents import (
    ObserverAgent, DiagnoserAgent, PlannerAgent, 
    FixerAgent, VerifierAgent, DocumenterAgent
)


class RepoMedicOrchestrator:
    """Orchestrates the multi-agent pipeline for dependency fixes."""
    
    def __init__(self, console: Optional[Console] = None, no_llm: bool = False):
        self.console = console or Console()
        self.no_llm = no_llm
        
        # Initialize agents with no_llm flag
        from .llm_service import get_llm_service
        llm_service = get_llm_service(no_llm=no_llm)
        
        self.observer = ObserverAgent(console, llm_service)
        self.diagnoser = DiagnoserAgent(console, llm_service)
        self.planner = PlannerAgent(console, llm_service)
        self.fixer = FixerAgent(console, llm_service)
        self.verifier = VerifierAgent(console, llm_service)
        self.documenter = DocumenterAgent(console, llm_service)
    
    def process_ci_failure(self, ci_log: str) -> List[ProcessingResult]:
        """Process CI log and return list of processing results."""
        
        self.console.print("\n🧱 [bold blue]RepoMedic Lite[/bold blue] - Autonomous Dependency Fixer\n")
        
        results = []
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=self.console,
        ) as progress:
            
            # Step 1: Detect failures
            task = progress.add_task("Detecting dependency failures...", total=None)
            failure_signals = self.observer.process(ci_log)
            progress.update(task, completed=True)
            
            if not failure_signals:
                self.console.print("✅ No dependency failures detected")
                return results
            
            # Process each failure
            for i, failure_signal in enumerate(failure_signals, 1):
                self.console.print(f"\n📋 Processing failure {i}/{len(failure_signals)}: {failure_signal.dependency_name}")
                
                result = self._process_single_failure(failure_signal, progress)
                if result:
                    results.append(result)
        
        # Summary
        successful_fixes = sum(1 for r in results if r.success)
        self.console.print(f"\n🎯 [bold green]Summary[/bold green]: {successful_fixes}/{len(results)} fixes successful")
        
        return results
    
    def _process_single_failure(
        self, 
        failure_signal: FailureSignal, 
        progress: Progress
    ) -> Optional[ProcessingResult]:
        """Process a single failure through the agent pipeline."""
        
        start_time = time.time()
        
        try:
            # Step 2: Diagnose
            task = progress.add_task(f"Diagnosing {failure_signal.dependency_name}...", total=None)
            diagnosis = self.diagnoser.process(failure_signal)
            progress.update(task, completed=True)
            
            # Step 3: Plan fix
            task = progress.add_task(f"Planning fix for {failure_signal.dependency_name}...", total=None)
            fix_plan = self.planner.process(failure_signal, diagnosis)
            progress.update(task, completed=True)
            
            if not fix_plan:
                self.console.print(f"❌ No viable fix plan for {failure_signal.dependency_name}")
                return None
            
            # Step 4: Apply fix
            task = progress.add_task(f"Applying fix for {failure_signal.dependency_name}...", total=None)
            patch = self.fixer.process(fix_plan)
            progress.update(task, completed=True)
            
            if not patch:
                self.console.print(f"❌ Failed to generate patch for {failure_signal.dependency_name}")
                return None
            
            # Step 5: Verify fix
            task = progress.add_task(f"Verifying fix for {failure_signal.dependency_name}...", total=None)
            verification = self.verifier.process(patch)
            progress.update(task, completed=True)
            
            # Create processing result
            processing_time = time.time() - start_time
            
            result = ProcessingResult(
                failure_signal=failure_signal,
                diagnosis=diagnosis,
                fix_plan=fix_plan,
                patch=patch,
                verification=verification,
                documentation="",  # Will be filled by documenter
                success=verification.status.value == "passed",
                processing_time_seconds=processing_time
            )
            
            # Step 6: Generate documentation
            task = progress.add_task(f"Documenting fix for {failure_signal.dependency_name}...", total=None)
            result.documentation = self.documenter.process(result)
            progress.update(task, completed=True)
            
            status = "✅" if result.success else "⚠️"
            self.console.print(f"{status} {failure_signal.dependency_name}: {verification.status.value}")
            
            return result
            
        except Exception as e:
            self.console.print(f"❌ Error processing {failure_signal.dependency_name}: {str(e)}")
            return None
    
    def apply_fixes(self, results: List[ProcessingResult], dry_run: bool = True) -> None:
        """Apply the generated fixes to the repository."""
        
        if dry_run:
            self.console.print("\n🔍 [bold yellow]DRY RUN MODE[/bold yellow] - No files will be modified\n")
        else:
            self.console.print("\n🔧 [bold red]APPLYING FIXES[/bold red] - Files will be modified\n")
        
        successful_results = [r for r in results if r.success]
        
        if not successful_results:
            self.console.print("No successful fixes to apply")
            return
        
        for result in successful_results:
            self.console.print(f"📝 Fix for {result.failure_signal.dependency_name}:")
            
            for file_change in result.patch.file_changes:
                self.console.print(f"  - {file_change.file_path}")
                
                if not dry_run:
                    try:
                        with open(file_change.file_path, 'w') as f:
                            f.write(file_change.modified_content)
                        self.console.print(f"    ✅ Applied")
                    except Exception as e:
                        self.console.print(f"    ❌ Failed: {e}")
                else:
                    self.console.print(f"    📋 Would modify")
    
    def generate_pr_documentation(self, results: List[ProcessingResult]) -> str:
        """Generate combined PR documentation for all fixes."""
        
        if not results:
            return "No fixes generated."
        
        successful_results = [r for r in results if r.success]
        
        if not successful_results:
            return "No successful fixes to document."
        
        if len(successful_results) == 1:
            return successful_results[0].documentation
        
        # Multiple fixes - create combined documentation
        doc_parts = []
        doc_parts.append("# 🔧 Multiple Dependency Fixes")
        doc_parts.append(f"\n**Automated dependency fixes applied by RepoMedic Lite**\n")
        doc_parts.append(f"Fixed {len(successful_results)} dependency issues:\n")
        
        for i, result in enumerate(successful_results, 1):
            dep_name = result.failure_signal.dependency_name
            strategy = result.fix_plan.strategy_type.value.replace('_', ' ').title()
            doc_parts.append(f"{i}. **{dep_name}**: {strategy}")
        
        doc_parts.append("\n---\n")
        
        # Include individual fix details
        for i, result in enumerate(successful_results, 1):
            doc_parts.append(f"## Fix {i}: {result.failure_signal.dependency_name}\n")
            doc_parts.append(result.documentation)
            doc_parts.append("\n---\n")
        
        return "\n".join(doc_parts)