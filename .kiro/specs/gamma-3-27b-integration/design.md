# Design Document: Gamma 3 27B Integration

## Overview

This design outlines the integration of Google's Gamma 3 27B model into the RepoMedic Lite system as an additional LLM provider. The integration leverages the model's strong JSON generation capabilities and multimodal features while maintaining backward compatibility with the existing provider architecture.

The design focuses on using OpenAI-compatible API endpoints for Gamma 3 27B, which allows us to reuse existing client patterns while adding provider-specific optimizations for JSON response handling and error recovery.

## Architecture

### Provider Integration Pattern

The Gamma 3 27B integration follows the established provider pattern in the LLM service:

```mermaid
graph TD
    A[LLM Service] --> B[Provider Factory]
    B --> C[Gemini Client]
    B --> D[OpenAI Client]
    B --> E[Anthropic Client]
    B --> F[Gamma 3 27B Client]
    
    F --> G[OpenAI-Compatible API]
    F --> H[JSON Response Validator]
    F --> I[Error Handler]
    
    G --> J[DeepInfra Endpoint]
    G --> K[OpenRouter Endpoint]
    G --> L[Google AI Studio Endpoint]
```

### Provider Priority System

The updated provider priority system includes Gamma 3 27B as a configurable option:

1. **Primary Provider**: Determined by `LLM_PROVIDER` environment variable
   - `gemini` → Gemini (existing default)
   - `gamma` → Gamma 3 27B (new option)
   - `openai` → OpenAI
   - `anthropic` → Anthropic

2. **Fallback Chain**: Automatic fallback when primary provider fails
   - If Gamma 3 27B is primary: Gamma → Gemini → OpenAI → Anthropic
   - If Gemini is primary: Gemini → OpenAI → Anthropic → Gamma 3 27B
   - If others are primary: [Primary] → Gemini → Gamma 3 27B → [Remaining]

## Components and Interfaces

### LLMProvider Enumeration Extension

```python
class LLMProvider(str, Enum):
    GEMINI = "gemini"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GAMMA = "gamma"  # New provider
    LOCAL = "local"
```

### Gamma 3 27B Client Interface

The Gamma 3 27B client implements the same interface as existing providers:

```python
class Gamma27BClient:
    def __init__(self, api_key: str, base_url: str, model: str):
        """Initialize with configurable endpoint and model."""
        
    def generate_response(self, system_prompt: str, user_prompt: str, 
                         temperature: float, max_tokens: int) -> str:
        """Generate response using OpenAI-compatible API."""
        
    def _validate_json_response(self, response: str) -> str:
        """Validate and clean JSON responses."""
        
    def _handle_api_error(self, error: Exception) -> None:
        """Handle provider-specific API errors."""
```

### Configuration Management

Environment variables for Gamma 3 27B configuration:

- `GAMMA_API_KEY`: API key for authentication
- `GAMMA_BASE_URL`: Base URL for API endpoint (default: configurable per provider)
- `GAMMA_MODEL`: Model identifier (default: "google/gemma-3-27b-it")
- `GAMMA_PROVIDER`: Specific provider (deepinfra, openrouter, google-ai-studio)

### JSON Response Validation System

A dedicated JSON validator handles Gamma 3 27B's response format:

```python
class JSONResponseValidator:
    def validate_and_extract(self, response: str) -> dict:
        """Extract and validate JSON from potentially mixed content."""
        
    def _extract_json_block(self, text: str) -> str:
        """Extract JSON from markdown code blocks or mixed text."""
        
    def _validate_failure_signals(self, data: list) -> list:
        """Validate FailureSignal structure in JSON arrays."""
        
    def _provide_fallback_structure(self, error: str) -> list:
        """Provide fallback structure when JSON is invalid."""
```

## Data Models

### Provider Configuration

```python
@dataclass
class ProviderConfig:
    provider: LLMProvider
    api_key: str
    base_url: str
    model: str
    max_retries: int = 3
    timeout: int = 30
    
@dataclass
class Gamma27BConfig(ProviderConfig):
    provider_service: str  # deepinfra, openrouter, google-ai-studio
    supports_structured_output: bool = True
    json_mode_available: bool = True
```

### Enhanced Error Handling

```python
class ProviderError(Exception):
    def __init__(self, provider: LLMProvider, message: str, 
                 original_error: Exception = None):
        self.provider = provider
        self.original_error = original_error
        super().__init__(f"{provider.value}: {message}")

class JSONParsingError(ProviderError):
    def __init__(self, provider: LLMProvider, response: str, 
                 parsing_error: Exception):
        self.response = response
        self.parsing_error = parsing_error
        super().__init__(provider, f"JSON parsing failed: {parsing_error}")
```

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Based on the prework analysis, here are the correctness properties for the Gamma 3 27B integration:

### Property 1: Provider Registration and Configuration
*For any* valid Gamma 3 27B configuration (API key, model, base URL), the LLM service should successfully initialize the provider and include it in the available providers list.
**Validates: Requirements 1.1, 1.2, 1.5, 6.1, 6.2, 6.5**

### Property 2: Provider Priority and Fallback Chain
*For any* provider configuration and failure scenario, the system should attempt providers in the correct priority order and automatically fall back to the next provider when one fails.
**Validates: Requirements 2.1, 2.2, 2.3, 5.1, 5.2**

### Property 3: Interface Consistency Across Providers
*For any* LLM request (generate_response, analyze_code, etc.), the system should provide identical interfaces and behavior regardless of which provider (including Gamma 3 27B) is active.
**Validates: Requirements 1.3, 4.1, 7.2, 7.4, 7.5**

### Property 4: JSON Response Processing
*For any* response from Gamma 3 27B (valid JSON, malformed JSON, or mixed content), the JSON parser should either successfully extract valid data or gracefully trigger fallback mechanisms without crashing.
**Validates: Requirements 3.1, 3.2, 3.4, 8.1, 8.2, 8.3**

### Property 5: Error Handling and Recovery
*For any* API error from Gamma 3 27B (authentication, rate limiting, network issues), the system should provide appropriate error messages, log sufficient debugging information, and trigger fallback or recovery mechanisms.
**Validates: Requirements 4.3, 5.4, 5.5, 6.3, 8.5**

### Property 6: Backward Compatibility
*For any* existing system configuration or agent code, adding Gamma 3 27B support should not change existing behavior when Gamma 3 27B is not configured or unavailable.
**Validates: Requirements 7.1, 7.3**

### Property 7: Data Validation and Structure
*For any* JSON response claiming to contain FailureSignal data, the system should validate required fields and provide appropriate defaults or fallback when data is incomplete.
**Validates: Requirements 3.5, 8.4**

## Error Handling

### Error Classification

1. **Configuration Errors**
   - Missing API key
   - Invalid base URL
   - Unsupported model identifier

2. **API Errors**
   - Authentication failures
   - Rate limiting
   - Network timeouts
   - Service unavailable

3. **Response Errors**
   - Malformed JSON
   - Missing required fields
   - Unexpected response format

### Error Recovery Strategy

```python
class ErrorRecoveryManager:
    def handle_provider_error(self, error: ProviderError, 
                            context: RequestContext) -> str:
        """Implement graduated error recovery."""
        
        if isinstance(error, JSONParsingError):
            return self._handle_json_error(error, context)
        elif isinstance(error, AuthenticationError):
            return self._handle_auth_error(error, context)
        elif isinstance(error, RateLimitError):
            return self._handle_rate_limit(error, context)
        else:
            return self._fallback_to_next_provider(context)
```

### Logging and Monitoring

- **Debug Level**: API request/response details
- **Info Level**: Provider switching events
- **Warning Level**: Recoverable errors and fallbacks
- **Error Level**: Unrecoverable failures

## Testing Strategy

### Unit Testing Approach

Unit tests focus on specific components and edge cases:

- **Provider Registration**: Test configuration parsing and client initialization
- **Authentication**: Test API key validation and connection establishment
- **JSON Validation**: Test parsing of various response formats
- **Error Handling**: Test specific error scenarios and recovery paths
- **Configuration Management**: Test environment variable processing

### Property-Based Testing Configuration

Property tests validate universal behaviors across all inputs:

- **Testing Framework**: Use `hypothesis` for Python property-based testing
- **Test Configuration**: Minimum 100 iterations per property test
- **Input Generation**: Generate random API keys, responses, configurations
- **Property Validation**: Each property test references its design document property

**Property Test Tags**: Each test includes a comment with format:
`# Feature: gamma-3-27b-integration, Property {number}: {property_text}`

### Integration Testing

- **End-to-End Flows**: Test complete request cycles through Observer agent
- **Provider Switching**: Test fallback scenarios with simulated failures
- **JSON Processing**: Test real Gamma 3 27B responses with various formats
- **Backward Compatibility**: Test existing functionality with new provider active

### Test Data Strategy

- **Mock Responses**: Create realistic Gamma 3 27B response samples
- **Error Scenarios**: Simulate various API failure modes
- **Configuration Variants**: Test different provider endpoint configurations
- **JSON Variations**: Test valid, malformed, and edge-case JSON responses