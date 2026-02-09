#!/bin/bash
# Run all tests with coverage

set -e

echo "Running tests with coverage..."
pytest tests/ \
    --cov=lambda_functions \
    --cov=lambda_layers \
    --cov-report=term-missing \
    --cov-report=html \
    --cov-report=xml \
    -v

echo ""
echo "✅ Tests complete!"
echo ""
echo "Coverage report available at: htmlcov/index.html"
