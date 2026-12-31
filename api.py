"""Uvicorn entry point: python -m uvicorn api:app --port 8765."""

from kelvin.main import create_app

app = create_app()
