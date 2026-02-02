"""Command-line interface for RepoMedic Lite."""

import os
import sys
from pathlib import Path
from typing import Optional

import click
from rich.console import Console
from rich.panel import Panel

from .orchestrator import RepoMedicOrchestrator


@click.command()
@click.option(
    '--ci-log', 
    type=click.Path(exists=True, readable=True),
    help='Path to CI log file containing dependency failures'
)
@click.option(
    '--log-text',
    type=str,
    help='CI log text directly as string'
)
@click.option(
    '--dry-run/--apply',
    default=True,
    help='Preview changes without applying them (default: dry-run)'
)
@click.option(
    '--output-doc',
    type=click.Path(),
    help='Output file for PR documentation'
)
@click.option(
    '--verbose', '-v',
    is_flag=True,
    help='Enable verbose output'
)
@click.option(
    '--llm-provider',
    type=click.Choice(['gemini', 'openai', 'anthropic']),
    help='LLM provider to use (overrides .env setting)'
)
@click.option(
    '--no-llm',
    is_flag=True,
    help='Disable LLM features and use rule-based processing only'
)
def main(
    ci_log: Optional[str],
    log_text: Optional[str], 
    dry_run: bool,
    output_doc: Optional[str],
    verbose: bool,
    llm_provider: Optional[str],
    no_llm: bool
) -> None:
    """RepoMedic Lite - Autonomous SDLC Agent for Dependency-Related CI Failures."""
    
    console = Console()
    
    # Configure LLM if not disabled
    if not no_llm:
        try:
            from .llm_service import LLMService, LLMProvider, set_llm_service
            
            if llm_provider:
                os.environ["LLM_PROVIDER"] = llm_provider
            
            # Test LLM connection
            llm_service = LLMService()
            set_llm_service(llm_service)
            
            if verbose:
                console.print(f"✅ LLM configured: {llm_service.provider.value} ({llm_service.model})")
                
        except Exception as e:
            console.print(f"⚠️ [yellow]LLM setup failed:[/yellow] {e}")
            console.print("💡 [dim]Continuing with rule-based processing only[/dim]")
            console.print("💡 [dim]Set up .env file with API keys to enable LLM features[/dim]")
            no_llm = True
    
    if no_llm and verbose:
        console.print("🔧 Running in rule-based mode (no LLM)")
    
    # Show banner
    banner_text = "[bold blue]🧱 RepoMedic Lite[/bold blue]\n"
    if no_llm:
        banner_text += "Rule-Based Dependency Fixer"
    else:
        banner_text += "AI-Powered Dependency Fixer"
        
    banner = Panel.fit(banner_text, border_style="blue")
    console.print(banner)
    
    # Validate input
    if not ci_log and not log_text:
        console.print("❌ [red]Error:[/red] Must provide either --ci-log or --log-text")
        console.print("\nExamples:")
        console.print("  repomedic-lite --ci-log ci_output.txt")
        console.print("  repomedic-lite --log-text 'ImportError: No module named requests'")
        sys.exit(1)
    
    # Read CI log
    if ci_log:
        try:
            with open(ci_log, 'r') as f:
                log_content = f.read()
            console.print(f"📄 Loaded CI log from: {ci_log}")
        except Exception as e:
            console.print(f"❌ [red]Error reading CI log:[/red] {e}")
            sys.exit(1)
    else:
        log_content = log_text
        console.print("📄 Using provided log text")
    
    if verbose:
        console.print(f"\n📋 [dim]Log content preview:[/dim]")
        preview = log_content[:200] + "..." if len(log_content) > 200 else log_content
        console.print(f"[dim]{preview}[/dim]\n")
    
    # Initialize orchestrator with no_llm flag
    orchestrator = RepoMedicOrchestrator(console, no_llm=no_llm)
    
    try:
        # Process failures
        results = orchestrator.process_ci_failure(log_content)
        
        if not results:
            console.print("\n✅ No dependency issues found or processed")
            return
        
        # Apply fixes if requested
        orchestrator.apply_fixes(results, dry_run=dry_run)
        
        # Generate documentation
        documentation = orchestrator.generate_pr_documentation(results)
        
        if output_doc:
            try:
                with open(output_doc, 'w') as f:
                    f.write(documentation)
                console.print(f"\n📝 Documentation saved to: {output_doc}")
            except Exception as e:
                console.print(f"❌ [red]Error saving documentation:[/red] {e}")
        else:
            console.print("\n📋 [bold]Generated Documentation:[/bold]")
            console.print(Panel(documentation, border_style="green"))
        
        # Show next steps
        successful_fixes = sum(1 for r in results if r.success)
        if successful_fixes > 0:
            console.print(f"\n🎉 [bold green]Success![/bold green] Fixed {successful_fixes} dependency issue(s)")
            
            if dry_run:
                console.print("\n💡 [yellow]Next steps:[/yellow]")
                console.print("  1. Review the proposed changes above")
                console.print("  2. Run with --apply to apply fixes")
                console.print("  3. Test your application")
                console.print("  4. Commit and create PR with generated documentation")
            else:
                console.print("\n💡 [yellow]Next steps:[/yellow]")
                console.print("  1. Test your application")
                console.print("  2. Commit changes")
                console.print("  3. Create PR with generated documentation")
        else:
            console.print("\n⚠️ [yellow]No fixes could be automatically applied[/yellow]")
            console.print("Manual intervention may be required")
    
    except KeyboardInterrupt:
        console.print("\n\n⏹️ Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        console.print(f"\n❌ [red]Unexpected error:[/red] {e}")
        if verbose:
            import traceback
            console.print(f"[dim]{traceback.format_exc()}[/dim]")
        sys.exit(1)


@click.command()
def demo() -> None:
    """Run a demo with sample CI failure logs."""
    
    console = Console()
    
    console.print("🎬 [bold blue]RepoMedic Lite Demo[/bold blue]\n")
    
    # Sample CI log with dependency issues
    sample_log = """
FAILED tests/test_app.py::test_import - ImportError: No module named 'requests'
ERROR: pip's dependency resolver does not currently take into account all the packages that are installed. This behaviour is the source of the following dependency conflicts.
flask 2.0.1 requires Werkzeug>=2.0, but you have werkzeug 1.0.1 which is incompatible.
FAILED tests/test_utils.py::test_deprecated - DeprecationWarning: find_packages is deprecated and will be removed in setuptools 65.0.0
"""
    
    console.print("📋 [dim]Sample CI log:[/dim]")
    console.print(Panel(sample_log.strip(), border_style="dim"))
    
    # Process with orchestrator
    orchestrator = RepoMedicOrchestrator(console)
    results = orchestrator.process_ci_failure(sample_log)
    
    if results:
        documentation = orchestrator.generate_pr_documentation(results)
        console.print("\n📝 [bold]Generated Documentation:[/bold]")
        console.print(Panel(documentation, border_style="green"))
    
    console.print("\n🎯 Demo completed!")


if __name__ == "__main__":
    main()