.PHONY: run test lint docker clean

# Run the app locally
run:
	python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Run tests
test:
	pytest tests/ -v

# Lint code
lint:
	ruff check app/ tests/

# Build and run with Docker
docker:
	docker-compose up --build

# Clean up
clean:
	rm -f audit.db
	find . -type d -name __pycache__ -exec rm -rf {} +
