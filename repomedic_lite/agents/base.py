"""Base agent class for RepoMedic Lite."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from rich.console import Console
from ..llm_service import get_llm_service, LLMService, MockLLMService


class BaseAgent(ABC):
    """Base class for all RepoMedic agents with LLM capabilities."""
    
    def __init__(self, console: Optional[Console] = None, llm_service: Optional[LLMService] = None):
        self.console = console or Console()
        self.llm_service = llm_service or get_llm_service()
        self.name = self.__class__.__name__
    
    def _is_no_llm_mode(self) -> bool:
        """Check if running in no-llm mode."""
        return isinstance(self.llm_service, MockLLMService)
    
    def log(self, message: str, style: str = "dim") -> None:
        """Log a message with agent context."""
        self.console.print(f"[{style}]{self.name}:[/{style}] {message}")
    
    def log_success(self, message: str) -> None:
        """Log a success message."""
        self.log(message, "green")
    
    def log_warning(self, message: str) -> None:
        """Log a warning message."""
        self.log(message, "yellow")
    
    def log_error(self, message: str) -> None:
        """Log an error message."""
        self.log(message, "red")
    
    def log_llm_call(self, task: str) -> None:
        """Log an LLM call."""
        self.log(f"🤖 Calling LLM for {task}...", "cyan")
    
    @abstractmethod
    def process(self, *args, **kwargs) -> Any:
        """Process input and return result."""
        pass