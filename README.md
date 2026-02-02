# 🧱 RepoMedic Lite

**AI-Powered Autonomous SDLC Agent for Dependency-Related CI Failures**

RepoMedic Lite is an autonomous, multi-agent SDLC system that detects, diagnoses, fixes, verifies, and documents dependency-version–related CI failures in Python repositories using advanced LLM capabilities.

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Easy Setup (Recommended)
```bash
# Interactive setup with Google Gemini + backup providers
python setup_repomedic.py
```

### 2. Manual Setup
```bash
# Copy the example environment file
cp .env.example .env

# Edit .env and add your API key:
# For Google Gemini (Primary - Recommended):
GOOGLE_API_KEY=your_google_api_key_here

# For OpenAI (Backup):
OPENAI_API_KEY=your_openai_api_key_here

# For Anthropic (Backup):
ANTHROPIC_API_KEY=your_anthropic_api_key_here
```

**Note**: The system automatically falls back to backup providers if the primary fails. You only need one API key, but having multiple provides better reliability.

### 3. Run RepoMedic Lite
```bash
# With CI log file
python -m repomedic_lite --ci-log path/to/ci_log.txt

# With direct log text
python -m repomedic_lite --log-text "ImportError: No module named 'requests'"

# Rule-based mode only (no LLM)
python -m repomedic_lite --no-llm --ci-log ci_log.txt
```

## LLM Integration

RepoMedic Lite uses a **Gemini-first** approach with intelligent fallback:

### Primary Provider: **Google Gemini** 🥇
- **Exclusive Primary**: When Gemini API key is available, it's used exclusively
- **Gemini 1.5 Pro** - Best performance and reasoning for dependency analysis
- **Gemini 1.5 Flash** - Faster processing option
- **Cost-effective** and high-quality results

### Backup Providers: **OpenAI & Anthropic** 🔄
- **Only used when Gemini is unavailable** (no API key or setup failure)
- **OpenAI GPT-4/GPT-3.5** - Reliable backup option
- **Anthropic Claude-3** - Alternative high-quality provider
- **Runtime failover** if Gemini encounters errors

### Priority System
1. **If `GOOGLE_API_KEY` is set** → Use Gemini exclusively
2. **If `GOOGLE_API_KEY` is not set** → Try OpenAI, then Anthropic
3. **If no API keys are set** → Use rule-based mode only

### Capabilities
- **Intelligent failure detection** - Beyond regex patterns
- **Deep root cause analysis** - Understanding complex dependency issues  
- **Strategic fix planning** - Considering ecosystem impact and risk
- **Automated code fixes** - Updating deprecated APIs and imports
- **Comprehensive documentation** - Human-readable explanations

## Architecture

- **Observer Agent**: Detects dependency failures using regex + LLM analysis
- **Diagnoser Agent**: Analyzes root causes with LLM-powered insights
- **Planner Agent**: Selects optimal fix strategies using intelligent planning
- **Fixer Agent**: Applies patches with LLM-generated code changes
- **Verifier Agent**: Validates fixes with comprehensive testing
- **Documenter Agent**: Generates PR documentation with detailed explanations

## Features

- ✅ **Hybrid Detection**: Regex patterns + LLM analysis for comprehensive failure detection
- ✅ **Intelligent Diagnosis**: LLM-powered root cause analysis beyond simple heuristics
- ✅ **Strategic Planning**: Context-aware fix strategy selection considering ecosystem impact
- ✅ **Automated Code Fixes**: LLM-generated code changes for API compatibility
- ✅ **Conservative Approach**: Verified-only fixes with clear risk assessment
- ✅ **PR-ready Documentation**: Detailed, human-readable fix explanations
- ✅ **Fallback Mode**: Rule-based processing when LLM is unavailable

## Examples

### Version Conflict Resolution
```bash
python -m repomedic_lite --log-text "ERROR: flask 2.0.1 has requirement Werkzeug>=2.0, but you have werkzeug 1.0.1"
```

### Import Error Fixing
```bash
python -m repomedic_lite --log-text "ImportError: No module named 'requests'"
```

### Deprecated API Updates
```bash
python -m repomedic_lite --log-text "DeprecationWarning: find_packages is deprecated"
```