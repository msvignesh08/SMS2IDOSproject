"""AWS Lambda adapter for the existing FastAPI application.

The application remains the same ASGI app used by Uvicorn locally. Mangum
translates Lambda Function URL / API Gateway HTTP API events into ASGI calls.
"""
from mangum import Mangum

from .main import app

handler = Mangum(app, lifespan="on")
