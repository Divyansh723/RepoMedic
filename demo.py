#!/usr/bin/env python3
"""Demo script for RepoMedic Lite with LLM capabilities."""

import sys
import os
from pathlib import Path
from rich.console import Console
from rich.panel import Panel

# Add the package to path for demo
sys.path.insert(0, str(Path(__file__).parent))

from repomedic_lite.orchestrator import RepoMedicOrchestrator


def main():
    """Run RepoMedic Lite demo."""
    console = Console()
    
    console.print("🎬 [bold blue]RepoMedic Lite Demo[/bold blue]\n")
    
    # Check if LLM is configured
    has_gemini = bool(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
    has_openai = bool(os.getenv("OPENAI_API_KEY"))
    has_anthropic = bool(os.getenv("ANTHROPIC_API_KEY"))
    
    if has_gemini:
        console.print("✅ [green]Google Gemini configured - running with AI-powered analysis[/green]")
    elif has_openai:
        console.print("✅ [yellow]OpenAI configured - running with backup AI provider[/yellow]")
    elif has_anthropic:
        console.print("✅ [yellow]Anthropic configured - running with backup AI provider[/yellow]")
    else:
        console.print("⚠️ [yellow]No LLM API keys found - running in rule-based mode[/yellow]")
        console.print("💡 [dim]Set GOOGLE_API_KEY (primary) or OPENAI_API_KEY/ANTHROPIC_API_KEY (backup) for full AI features[/dim]")
    
    # Sample CI logs with different types of failures
    sample_logs = {
        "Version Conflicts": """
ERROR: flask 2.0.1 has requirement Werkzeug>=2.0, but you have werkzeug 1.0.1 which is incompatible.
ERROR: pandas 1.5.0 has requirement numpy>=1.20.0, but you have numpy 1.19.5 which is incompatible.
        """,
        
        "Import Errors": """
FAILED tests/test_api.py::test_requests - ImportError: No module named 'requests'
FAILED tests/test_data.py::test_pandas - ModuleNotFoundError: No module named 'pandas'
        """,
        
        "Deprecated APIs": """
DeprecationWarning: find_packages is deprecated and will be removed in setuptools 65.0.0
FutureWarning: DataFrame.append is deprecated and will be removed in pandas 2.0.0
        """
    }
    
    try:
        orchestrator = RepoMedicOrchestrator(console)
        
        for scenario, log_content in sample_logs.items():
            console.print(f"\n📋 [bold cyan]Scenario: {scenario}[/bold cyan]")
            console.print(Panel(log_content.strip(), title="CI Log", border_style="dim"))
            
            # Process the failure
            results = orchestrator.process_ci_failure(log_content)
            
            if results:
                # Show first result documentation
                console.print("\n📝 [bold]Sample Fix Documentation:[/bold]")
                doc_preview = results[0].documentation[:500] + "..." if len(results[0].documentation) > 500 else results[0].documentation
                console.print(Panel(doc_preview, border_style="green"))
            
            console.print("\n" + "="*60)
    
    except Exception as e:
        console.print(f"\n❌ [red]Demo failed:[/red] {e}")
        if "API" in str(e):
            console.print("💡 [dim]This might be due to missing or invalid API keys[/dim]")
            console.print("💡 [dim]Try running with --no-llm flag for rule-based mode[/dim]")
        return
    
    console.print("\n🎯 [bold green]Demo completed![/bold green]")
    console.print("\nTo use RepoMedic Lite:")
    console.print("  # With Google Gemini (primary - recommended)")
    console.print("  python -m repomedic_lite --ci-log path/to/ci_log.txt")
    console.print("  # With specific provider")
    console.print("  python -m repomedic_lite --llm-provider gemini --ci-log path/to/ci_log.txt")
    console.print("  # Rule-based only")
    console.print("  python -m repomedic_lite --no-llm --ci-log path/to/ci_log.txt")
    console.print("  # Direct text input")
    console.print("  python -m repomedic_lite --log-text 'ImportError: No module named requests'")


if __name__ == "__main__":
    main()