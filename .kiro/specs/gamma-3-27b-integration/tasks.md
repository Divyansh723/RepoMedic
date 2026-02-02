# Implementation Plan: Gamma 3 27B Integration

## Overview

This implementation plan integrates Google's Gamma 3 27B model into the RepoMedic Lite system as an additional LLM provider. The approach focuses on extending the existing provider architecture while maintaining backward compatibility and adding robust JSON response handling.

## Tasks

- [x] 1. Extend LLM provider enumeration and configuration
  - Add GAMMA to LLMProvider enum in llm_service.py
  - Add environment variable support for GAMMA_API_KEY, GAMMA_MODEL, GAMMA_BASE_URL, GAMMA_PROVIDER
  - Update .env.example with Gamma 3 27B configuration examples
  - _Requirements: 1.4, 6.1, 6.2, 6.4_

- [ ] 2. Implement Gamma 3 27B client class
  - [x] 2.1 Create Gamma27BClient class with OpenAI-compatible interface
    - Implement __init__ method with configurable endpoint support
    - Add support for multiple providers (DeepInfra, OpenRouter, Google AI Studio)
    - Implement authentication using Bearer token pattern
    - _Requirements: 4.1, 4.2_

  - [ ] 2.2 Write property test for client initialization
    - **Property 1: Provider Registration and Configuration**
    - **Validates: Requirements 1.1, 1.2, 1.5, 6.1, 6.2, 6.5**

  - [x] 2.3 Implement _generate_gamma method in LLMService
    - Add OpenAI-compatible API call using requests or httpx
    - Handle system/user prompt formatting for chat completions
    - Support temperature and max_tokens parameters
    - _Requirements: 1.3, 4.4_

  - [ ] 2.4 Write property test for API parameter handling
    - **Property 3: Interface Consistency Across Providers**
    - **Validates: Requirements 1.3, 4.1, 7.2, 7.4, 7.5**

- [ ] 3. Add JSON response validation system
  - [x] 3.1 Create JSONResponseValidator class
    - Implement validate_and_extract method for mixed content responses
    - Add _extract_json_block method for markdown code block extraction
    - Implement _validate_failure_signals for FailureSignal structure validation
    - _Requirements: 3.4, 8.1, 8.2, 8.3_

  - [ ] 3.2 Write property test for JSON validation
    - **Property 4: JSON Response Processing**
    - **Validates: Requirements 3.1, 3.2, 3.4, 8.1, 8.2, 8.3**

  - [x] 3.3 Integrate JSON validator into Observer agent
    - Update _llm_detection method to use JSONResponseValidator
    - Add fallback handling for JSON parsing failures
    - Ensure graceful degradation to regex detection
    - _Requirements: 3.2, 3.3_

  - [ ] 3.4 Write property test for data validation
    - **Property 7: Data Validation and Structure**
    - **Validates: Requirements 3.5, 8.4**

- [ ] 4. Checkpoint - Test core functionality
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 5. Implement provider priority and fallback system
  - [x] 5.1 Update _setup_providers method to include Gamma 3 27B
    - Add Gamma 3 27B client initialization logic
    - Implement provider priority configuration based on LLM_PROVIDER
    - Add Gamma 3 27B to fallback chain logic
    - _Requirements: 2.1, 2.2, 2.3_

  - [ ] 5.2 Write property test for provider priority
    - **Property 2: Provider Priority and Fallback Chain**
    - **Validates: Requirements 2.1, 2.2, 2.3, 5.1, 5.2**

  - [ ] 5.3 Update generate_response method for Gamma 3 27B support
    - Add Gamma 3 27B to provider attempt logic
    - Ensure fallback chain includes Gamma 3 27B appropriately
    - Maintain existing provider priority when Gamma is not primary
    - _Requirements: 5.1, 5.2_

  - [ ] 5.4 Write property test for fallback behavior
    - **Property 2: Provider Priority and Fallback Chain**
    - **Validates: Requirements 2.1, 2.2, 2.3, 5.1, 5.2**

- [ ] 6. Implement error handling and recovery
  - [ ] 6.1 Create enhanced error classes
    - Add ProviderError base class with provider identification
    - Implement JSONParsingError for JSON-specific failures
    - Add appropriate error messages and debugging information
    - _Requirements: 4.3, 5.4, 6.3_

  - [ ] 6.2 Update error handling in Gamma 3 27B client
    - Handle authentication errors with clear messages
    - Add rate limiting error detection and messaging
    - Implement network timeout and connection error handling
    - _Requirements: 4.3, 4.5, 5.4_

  - [ ] 6.3 Write property test for error handling
    - **Property 5: Error Handling and Recovery**
    - **Validates: Requirements 4.3, 5.4, 5.5, 6.3, 8.5**

- [ ] 7. Add runtime provider switching support
  - [ ] 7.1 Update switch_provider method for Gamma 3 27B
    - Add Gamma 3 27B to supported providers in switch_provider
    - Ensure manual switching works correctly
    - Update get_available_providers to include Gamma when configured
    - _Requirements: 2.4, 1.5_

  - [ ] 7.2 Write unit tests for provider switching
    - Test manual switching to Gamma 3 27B
    - Test provider availability reporting
    - _Requirements: 2.4, 1.5_

- [ ] 8. Ensure backward compatibility
  - [ ] 8.1 Add backward compatibility checks
    - Ensure existing behavior when Gamma 3 27B is not configured
    - Verify existing provider configurations continue working
    - Test that agents work without modification
    - _Requirements: 7.1, 7.2, 7.3, 7.5_

  - [ ] 8.2 Write property test for backward compatibility
    - **Property 6: Backward Compatibility**
    - **Validates: Requirements 7.1, 7.3**

- [ ] 9. Integration and comprehensive testing
  - [ ] 9.1 Update Observer agent integration
    - Ensure Observer works with Gamma 3 27B responses
    - Test JSON parsing with real Gamma 3 27B response formats
    - Verify fallback to regex detection works correctly
    - _Requirements: 3.3, 7.3_

  - [ ] 9.2 Write integration tests for Observer agent
    - Test end-to-end CI log processing with Gamma 3 27B
    - Test JSON parsing failure scenarios
    - Test fallback mechanisms
    - _Requirements: 3.2, 3.3_

  - [ ] 9.3 Add logging and monitoring
    - Add debug logging for Gamma 3 27B API calls
    - Implement provider switching event logging
    - Add error logging with sufficient debugging detail
    - _Requirements: 5.4, 8.5_

- [ ] 10. Final checkpoint - Comprehensive validation
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Each task references specific requirements for traceability
- Property tests validate universal correctness properties with minimum 100 iterations
- Unit tests focus on specific examples and edge cases
- Integration tests verify end-to-end functionality with real API responses
- Checkpoints ensure incremental validation and allow for user feedback