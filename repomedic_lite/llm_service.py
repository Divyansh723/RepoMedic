"""LLM service for RepoMedic Lite agents with Google Gemini primary and fallback providers."""

import os
from typing import Optional, Dict, Any, List
from enum import Enum
import time
import json
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class LLMProvider(str, Enum):
    """Supported LLM providers in priority order."""
    GEMINI = "gemini"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GAMMA = "gamma"  # Gamma 3 27B model support
    LOCAL = "local"  # For future local model support


class MockLLMService:
    """Mock LLM service for no-llm mode."""
    
    def __init__(self):
        self.provider = LLMProvider.LOCAL
        self.model = "rule-based"
        self.current_provider = LLMProvider.LOCAL
    
    def generate_response(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        return "Mock LLM response - rule-based mode active"
    
    def analyze_code(self, code: str, context: str = "", task: str = "analyze") -> str:
        return "Code analysis not available in rule-based mode"
    
    def generate_fix(self, problem_description: str, current_code: str, requirements: str = "", constraints: List[str] = None) -> str:
        return "Code fix generation not available in rule-based mode"
    
    def get_available_providers(self) -> List[LLMProvider]:
        return [LLMProvider.LOCAL]
    
    def switch_provider(self, provider: LLMProvider) -> bool:
        return False


class Gamma27BClient:
    """Client for Gamma 3 27B model using OpenAI-compatible API."""
    
    def __init__(self, api_key: str, base_url: str = None, model: str = None, provider_service: str = "deepinfra"):
        """Initialize Gamma 3 27B client with configurable endpoint support."""
        self.api_key = api_key
        self.model = model or "google/gemma-3-27b-it"
        self.provider_service = provider_service
        
        # Configure base URL based on provider service
        if base_url:
            self.base_url = base_url
        else:
            self.base_url = self._get_default_base_url(provider_service)
        
        self.timeout = 30
        self.max_retries = 3
    
    def _get_default_base_url(self, provider_service: str) -> str:
        """Get default base URL for different provider services."""
        urls = {
            "deepinfra": "https://api.deepinfra.com/v1/openai",
            "openrouter": "https://openrouter.ai/api/v1",
            "google-ai-studio": "https://generativelanguage.googleapis.com/v1beta"
        }
        return urls.get(provider_service, urls["deepinfra"])
    
    def generate_response(self, system_prompt: str, user_prompt: str, 
                         temperature: float = 0.1, max_tokens: int = 2000) -> str:
        """Generate response using OpenAI-compatible API."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # Format messages for chat completion
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        
        url = f"{self.base_url}/chat/completions"
        
        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    url, 
                    headers=headers, 
                    json=payload, 
                    timeout=self.timeout
                )
                response.raise_for_status()
                
                result = response.json()
                
                if "choices" in result and len(result["choices"]) > 0:
                    content = result["choices"][0]["message"]["content"]
                    return content.strip()
                else:
                    raise ValueError("Invalid response format from Gamma 3 27B API")
                    
            except requests.exceptions.RequestException as e:
                if attempt == self.max_retries - 1:
                    raise RuntimeError(f"Gamma 3 27B API request failed after {self.max_retries} attempts: {e}")
                time.sleep(2 ** attempt)  # Exponential backoff
            except (KeyError, ValueError) as e:
                raise RuntimeError(f"Failed to parse Gamma 3 27B response: {e}")
        
        raise RuntimeError("Gamma 3 27B API request failed")
    
    def _validate_json_response(self, response: str) -> str:
        """Validate and clean JSON responses from Gamma 3 27B."""
        # Try to extract JSON from markdown code blocks
        if "```json" in response:
            start = response.find("```json") + 7
            end = response.find("```", start)
            if end != -1:
                response = response[start:end].strip()
        elif "```" in response:
            # Handle generic code blocks
            start = response.find("```") + 3
            end = response.find("```", start)
            if end != -1:
                potential_json = response[start:end].strip()
                # Check if it looks like JSON
                if potential_json.startswith(('[', '{')):
                    response = potential_json
        
        # Try to parse and validate JSON
        try:
            json.loads(response)
            return response
        except json.JSONDecodeError:
            # If not valid JSON, return original response
            return response
    
    def _handle_api_error(self, error: Exception) -> None:
        """Handle provider-specific API errors."""
        if isinstance(error, requests.exceptions.HTTPError):
            status_code = error.response.status_code
            if status_code == 401:
                raise RuntimeError("Gamma 3 27B authentication failed. Check your API key.")
            elif status_code == 429:
                raise RuntimeError("Gamma 3 27B rate limit exceeded. Please try again later.")
            elif status_code >= 500:
                raise RuntimeError("Gamma 3 27B service unavailable. Please try again later.")
            else:
                raise RuntimeError(f"Gamma 3 27B API error: {status_code}")
        elif isinstance(error, requests.exceptions.Timeout):
            raise RuntimeError("Gamma 3 27B request timed out.")
        elif isinstance(error, requests.exceptions.ConnectionError):
            raise RuntimeError("Failed to connect to Gamma 3 27B service.")
        else:
            raise RuntimeError(f"Gamma 3 27B client error: {error}")


class JSONResponseValidator:
    """Validates and extracts JSON from potentially mixed content responses."""
    
    def __init__(self):
        self.required_failure_fields = ["dependency_name", "error_type"]
    
    def validate_and_extract(self, response: str) -> dict:
        """Extract and validate JSON from potentially mixed content."""
        try:
            # First try to extract JSON block
            json_text = self._extract_json_block(response)
            
            # Parse the JSON
            data = json.loads(json_text)
            
            # Validate structure if it's a list (for FailureSignal arrays)
            if isinstance(data, list):
                data = self._validate_failure_signals(data)
            
            return data
            
        except json.JSONDecodeError as e:
            print(f"⚠️ JSON parsing failed: {e}")
            return self._provide_fallback_structure(str(e))
        except Exception as e:
            print(f"⚠️ JSON validation failed: {e}")
            return self._provide_fallback_structure(str(e))
    
    def _extract_json_block(self, text: str) -> str:
        """Extract JSON from markdown code blocks or mixed text."""
        # Remove leading/trailing whitespace
        text = text.strip()
        
        # Try to extract from markdown code blocks
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end != -1:
                return text[start:end].strip()
        
        # Try generic code blocks
        if "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            if end != -1:
                potential_json = text[start:end].strip()
                # Check if it looks like JSON
                if potential_json.startswith(('[', '{')):
                    return potential_json
        
        # Look for JSON-like content (starts with [ or {)
        for line in text.split('\n'):
            line = line.strip()
            if line.startswith(('[', '{')):
                # Try to find the end of JSON
                brace_count = 0
                bracket_count = 0
                json_end = 0
                
                for i, char in enumerate(line):
                    if char == '{':
                        brace_count += 1
                    elif char == '}':
                        brace_count -= 1
                    elif char == '[':
                        bracket_count += 1
                    elif char == ']':
                        bracket_count -= 1
                    
                    if brace_count == 0 and bracket_count == 0 and i > 0:
                        json_end = i + 1
                        break
                
                if json_end > 0:
                    return line[:json_end]
                else:
                    return line
        
        # If no JSON structure found, return original text
        return text
    
    def _validate_failure_signals(self, data: list) -> list:
        """Validate FailureSignal structure in JSON arrays."""
        validated_data = []
        
        for item in data:
            if not isinstance(item, dict):
                continue
            
            # Ensure required fields exist
            validated_item = {}
            validated_item["dependency_name"] = item.get("dependency_name", "unknown")
            validated_item["error_type"] = item.get("error_type", "import_error")
            
            # Add optional fields if present
            if "installed_version" in item:
                validated_item["installed_version"] = item["installed_version"]
            if "required_version" in item:
                validated_item["required_version"] = item["required_version"]
            if "error_message" in item:
                validated_item["error_message"] = item["error_message"]
            if "line_number" in item:
                validated_item["line_number"] = item["line_number"]
            
            validated_data.append(validated_item)
        
        return validated_data
    
    def _provide_fallback_structure(self, error: str) -> list:
        """Provide fallback structure when JSON is invalid."""
        print(f"⚠️ Using fallback JSON structure due to parsing error: {error}")
        return []  # Return empty array as fallback


class LLMService:
    """Service for interacting with LLM providers with automatic fallback."""
    
    def __init__(self, primary_provider: LLMProvider = LLMProvider.GEMINI):
        self.primary_provider = primary_provider
        self.fallback_providers = [LLMProvider.OPENAI, LLMProvider.ANTHROPIC]
        self.current_provider = None
        self.clients = {}
        self.models = {}
        
        self._setup_providers()
    
    def _setup_providers(self) -> None:
        """Setup LLM providers with Gemini as primary, others only as fallback."""
        
        # Setup Google Gemini (Primary - always try first)
        gemini_available = False
        try:
            from google import genai
            api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
            if api_key:
                client = genai.Client(api_key=api_key)
                self.clients[LLMProvider.GEMINI] = client
                self.models[LLMProvider.GEMINI] = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
                self.current_provider = LLMProvider.GEMINI
                gemini_available = True
                print("✅ Google Gemini configured as primary provider")
        except ImportError:
            print("⚠️ Google Gemini package not available")
        except Exception as e:
            print(f"⚠️ Failed to setup Gemini: {e}")
        
        # Setup Gamma 3 27B (Can be primary or backup)
        gamma_available = False
        try:
            api_key = os.getenv("GAMMA_API_KEY")
            if api_key:
                base_url = os.getenv("GAMMA_BASE_URL")
                model = os.getenv("GAMMA_MODEL", "google/gemma-3-27b-it")
                provider_service = os.getenv("GAMMA_PROVIDER", "deepinfra")
                
                client = Gamma27BClient(
                    api_key=api_key,
                    base_url=base_url,
                    model=model,
                    provider_service=provider_service
                )
                self.clients[LLMProvider.GAMMA] = client
                self.models[LLMProvider.GAMMA] = model
                
                # Set as current provider if configured as primary
                if self.primary_provider == LLMProvider.GAMMA:
                    self.current_provider = LLMProvider.GAMMA
                    print("✅ Gamma 3 27B configured as primary provider")
                elif not self.current_provider:
                    self.current_provider = LLMProvider.GAMMA
                    print("✅ Gamma 3 27B configured as backup provider")
                else:
                    print("✅ Gamma 3 27B configured as backup provider")
                
                gamma_available = True
        except Exception as e:
            print(f"⚠️ Failed to setup Gamma 3 27B: {e}")
        
        # Only setup backup providers if primary is not available
        if not gemini_available and not (gamma_available and self.primary_provider == LLMProvider.GAMMA):
            print("🔄 Primary provider not available, setting up backup providers...")
            
            # Setup OpenAI (Backup)
            try:
                import openai
                api_key = os.getenv("OPENAI_API_KEY")
                if api_key:
                    self.clients[LLMProvider.OPENAI] = openai.OpenAI(api_key=api_key)
                    self.models[LLMProvider.OPENAI] = os.getenv("OPENAI_MODEL", "gpt-4")
                    if not self.current_provider:
                        self.current_provider = LLMProvider.OPENAI
                        print("✅ OpenAI configured as backup provider")
            except ImportError:
                print("⚠️ OpenAI package not available")
            except Exception as e:
                print(f"⚠️ Failed to setup OpenAI: {e}")
            
            # Setup Anthropic (Backup)
            try:
                from anthropic import Anthropic
                api_key = os.getenv("ANTHROPIC_API_KEY")
                if api_key:
                    self.clients[LLMProvider.ANTHROPIC] = Anthropic(api_key=api_key)
                    self.models[LLMProvider.ANTHROPIC] = os.getenv("ANTHROPIC_MODEL", "claude-3-sonnet-20240229")
                    if not self.current_provider:
                        self.current_provider = LLMProvider.ANTHROPIC
                        print("✅ Anthropic configured as backup provider")
            except ImportError:
                print("⚠️ Anthropic package not available")
            except Exception as e:
                print(f"⚠️ Failed to setup Anthropic: {e}")
        
        if not self.current_provider:
            raise ValueError("No LLM providers configured. Please set GOOGLE_API_KEY (primary), GAMMA_API_KEY, or OPENAI_API_KEY/ANTHROPIC_API_KEY (backup) in environment variables.")
    
    @property
    def provider(self) -> LLMProvider:
        """Get current active provider."""
        return self.current_provider
    
    @property
    def model(self) -> str:
        """Get current model name."""
        return self.models.get(self.current_provider, "unknown")
    
    def generate_response(
        self, 
        system_prompt: str, 
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2000
    ) -> str:
        """Generate a response with primary provider first, then fallback chain."""
        
        # Try primary provider first
        if self.current_provider and self.current_provider in self.clients:
            try:
                return self._generate_with_provider(
                    self.current_provider, system_prompt, user_prompt, temperature, max_tokens
                )
            except Exception as e:
                print(f"⚠️ {self.current_provider.value} failed: {e}")
                print("🔄 Falling back to backup providers...")
        
        # Define fallback order based on primary provider
        if self.primary_provider == LLMProvider.GAMMA:
            fallback_order = [LLMProvider.GEMINI, LLMProvider.OPENAI, LLMProvider.ANTHROPIC]
        elif self.primary_provider == LLMProvider.GEMINI:
            fallback_order = [LLMProvider.OPENAI, LLMProvider.ANTHROPIC, LLMProvider.GAMMA]
        else:
            fallback_order = [LLMProvider.GEMINI, LLMProvider.GAMMA, LLMProvider.OPENAI, LLMProvider.ANTHROPIC]
        
        # Try backup providers in fallback order
        for provider in fallback_order:
            if provider in self.clients and provider != self.current_provider:
                try:
                    print(f"🔄 Trying backup provider: {provider.value}")
                    response = self._generate_with_provider(
                        provider, system_prompt, user_prompt, temperature, max_tokens
                    )
                    self.current_provider = provider  # Update current provider
                    return response
                except Exception as e:
                    print(f"⚠️ Backup provider {provider.value} failed: {e}")
                    continue
        
        raise RuntimeError("All LLM providers failed or no providers available")
    
    def _generate_with_provider(
        self,
        provider: LLMProvider,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int
    ) -> str:
        """Generate response with specific provider."""
        
        if provider == LLMProvider.GEMINI:
            return self._generate_gemini(system_prompt, user_prompt, temperature, max_tokens)
        elif provider == LLMProvider.OPENAI:
            return self._generate_openai(system_prompt, user_prompt, temperature, max_tokens)
        elif provider == LLMProvider.ANTHROPIC:
            return self._generate_anthropic(system_prompt, user_prompt, temperature, max_tokens)
        elif provider == LLMProvider.GAMMA:
            return self._generate_gamma(system_prompt, user_prompt, temperature, max_tokens)
        else:
            raise ValueError(f"Unsupported provider: {provider}")
    
    def _generate_gemini(
        self, 
        system_prompt: str, 
        user_prompt: str, 
        temperature: float, 
        max_tokens: int
    ) -> str:
        """Generate response using Google Gemini."""
        client = self.clients[LLMProvider.GEMINI]
        
        # Combine system and user prompts for Gemini
        combined_prompt = f"{system_prompt}\n\nUser Request: {user_prompt}"
        
        response = client.models.generate_content(
            model=self.models[LLMProvider.GEMINI],
            contents=combined_prompt
        )
        return response.text.strip()
    
    def _generate_openai(
        self, 
        system_prompt: str, 
        user_prompt: str, 
        temperature: float, 
        max_tokens: int
    ) -> str:
        """Generate response using OpenAI."""
        client = self.clients[LLMProvider.OPENAI]
        
        response = client.chat.completions.create(
            model=self.models[LLMProvider.OPENAI],
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content.strip()
    
    def _generate_anthropic(
        self, 
        system_prompt: str, 
        user_prompt: str, 
        temperature: float, 
        max_tokens: int
    ) -> str:
        """Generate response using Anthropic Claude."""
        client = self.clients[LLMProvider.ANTHROPIC]
        
        response = client.messages.create(
            model=self.models[LLMProvider.ANTHROPIC],
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.content[0].text.strip()
    
    def _generate_gamma(
        self, 
        system_prompt: str, 
        user_prompt: str, 
        temperature: float, 
        max_tokens: int
    ) -> str:
        """Generate response using Gamma 3 27B."""
        client = self.clients[LLMProvider.GAMMA]
        
        return client.generate_response(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens
        )
    
    def analyze_code(
        self, 
        code: str, 
        context: str = "",
        task: str = "analyze"
    ) -> str:
        """Analyze code with specific context and task."""
        
        system_prompt = f"""You are an expert Python developer and dependency management specialist.
Your task is to {task} the provided code in the context of dependency-related issues.

Key principles:
- Be precise and conservative in your analysis
- Focus on dependency-related problems and solutions
- Provide actionable, specific recommendations
- Consider backward compatibility and ecosystem impact
- Explain your reasoning clearly

Context: {context}"""

        user_prompt = f"""Please analyze this code:

```python
{code}
```

Provide your analysis focusing on dependency-related aspects."""

        return self.generate_response(system_prompt, user_prompt)
    
    def generate_fix(
        self, 
        problem_description: str,
        current_code: str,
        requirements: str = "",
        constraints: List[str] = None
    ) -> str:
        """Generate a fix for a dependency-related problem."""
        
        constraints = constraints or []
        constraints_text = "\n".join(f"- {c}" for c in constraints)
        
        system_prompt = """You are an expert Python developer specializing in dependency management and code fixes.
Your task is to generate precise, minimal fixes for dependency-related issues.

Guidelines:
- Make minimal, targeted changes only
- Preserve existing functionality
- Consider version compatibility
- Provide clear explanations for changes
- Follow Python best practices
- Be conservative - avoid unnecessary changes"""

        user_prompt = f"""Problem: {problem_description}

Current Code:
```python
{current_code}
```

Current Requirements:
```
{requirements}
```

Constraints:
{constraints_text}

Please provide a specific fix with explanation."""

        return self.generate_response(system_prompt, user_prompt)
    
    def get_available_providers(self) -> List[LLMProvider]:
        """Get list of available/configured providers."""
        return list(self.clients.keys())
    
    def switch_provider(self, provider: LLMProvider) -> bool:
        """Manually switch to a specific provider."""
        if provider in self.clients:
            self.current_provider = provider
            return True
        return False


# Global LLM service instance
_llm_service: Optional[LLMService] = None


def get_llm_service(no_llm: bool = False) -> LLMService:
    """Get or create the global LLM service instance."""
    global _llm_service
    
    if no_llm:
        return MockLLMService()
    
    if _llm_service is None:
        # Determine primary provider from environment
        provider_name = os.getenv("LLM_PROVIDER", "gemini").lower()
        try:
            primary_provider = LLMProvider(provider_name)
        except ValueError:
            primary_provider = LLMProvider.GEMINI
            
        _llm_service = LLMService(primary_provider)
    
    return _llm_service


def set_llm_service(service: LLMService) -> None:
    """Set the global LLM service instance."""
    global _llm_service
    _llm_service = service