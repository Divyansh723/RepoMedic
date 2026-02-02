"""Data models for RepoMedic Lite."""

from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class FailureType(str, Enum):
    """Types of dependency failures."""
    VERSION_CONFLICT = "version_conflict"
    IMPORT_ERROR = "import_error"
    DEPRECATED_API = "deprecated_api"
    MISSING_DEPENDENCY = "missing_dependency"


class StrategyType(str, Enum):
    """Fix strategy types."""
    DOWNGRADE = "downgrade"
    UPGRADE = "upgrade"
    PIN_VERSION = "pin_version"
    CODE_CHANGE = "code_change"


class RiskLevel(str, Enum):
    """Risk levels for fixes."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class VerificationStatus(str, Enum):
    """Verification result status."""
    PASSED = "passed"
    FAILED = "failed"
    INCONCLUSIVE = "inconclusive"


class FailureSignal(BaseModel):
    """Detected failure signal from CI logs."""
    dependency_name: str
    installed_version: Optional[str] = None
    required_version: Optional[str] = None
    error_type: FailureType
    error_message: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None


class Diagnosis(BaseModel):
    """Root cause analysis result."""
    failure_class: FailureType
    root_cause_explanation: str
    affected_dependencies: List[str]
    confidence_score: float = Field(ge=0.0, le=1.0)


class FixPlan(BaseModel):
    """Planned fix strategy."""
    strategy_type: StrategyType
    target_dependency: str
    from_version: Optional[str] = None
    to_version: Optional[str] = None
    rationale: str
    risk_level: RiskLevel
    estimated_impact: str


class FileChange(BaseModel):
    """Individual file change."""
    file_path: str
    original_content: str
    modified_content: str
    change_type: str  # "requirements", "source_code"


class Patch(BaseModel):
    """Generated patch with file changes."""
    file_changes: List[FileChange]
    summary: str
    diff: str


class VerificationResult(BaseModel):
    """Verification outcome."""
    status: VerificationStatus
    confidence_score: float = Field(ge=0.0, le=1.0)
    test_output: Optional[str] = None
    new_failures: List[str] = Field(default_factory=list)
    verification_method: str


class ProcessingResult(BaseModel):
    """Complete processing result."""
    failure_signal: FailureSignal
    diagnosis: Diagnosis
    fix_plan: FixPlan
    patch: Patch
    verification: VerificationResult
    documentation: str
    success: bool
    processing_time_seconds: float