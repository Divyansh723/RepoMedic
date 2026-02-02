.PHONY: install test demo clean lint format setup-env

# Install dependencies
install:
	pip install -r requirements.txt
	pip install -e .

# Setup environment file
setup-env:
	@if [ ! -f .env ]; then \
		cp .env.example .env; \
		echo "Created .env file from template"; \
		echo "Please edit .env and add your API keys"; \
	else \
		echo ".env file already exists"; \
	fi

# Run tests
test:
	pytest tests/ -v

# Run demo (with LLM if configured)
demo:
	python demo.py

# Run demo without LLM
demo-no-llm:
	python -m repomedic_lite --no-llm --log-text "ImportError: No module named 'requests'"

# Run CLI demo
cli-demo:
	python -m repomedic_lite --log-text "ImportError: No module named 'requests'"

# Clean up
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf build/ dist/ *.egg-info/

# Lint code
lint:
	flake8 repomedic_lite/ tests/
	mypy repomedic_lite/

# Format code
format:
	black repomedic_lite/ tests/ demo.py

# Install in development mode with LLM setup
dev-install: install setup-env
	pip install pytest pytest-cov black flake8 mypy

# Run example with sample CI log
example:
	python -m repomedic_lite --ci-log examples/sample_ci_logs/version_conflict.txt --dry-run

# Test LLM connection (requires API keys)
test-llm:
	python -c "from repomedic_lite.llm_service import LLMService; llm = LLMService(); print('LLM connection successful:', llm.provider.value, 'using', llm.model); print('Available providers:', [p.value for p in llm.get_available_providers()])"

# Test specifically with Gemini (if configured)
test-gemini:
	GOOGLE_API_KEY=${GOOGLE_API_KEY} python -c "from repomedic_lite.llm_service import LLMService, LLMProvider; llm = LLMService(LLMProvider.GEMINI); print('Gemini test successful:', llm.model)"