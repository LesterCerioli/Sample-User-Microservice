"""
Use Microservice - Python

This package provides user management and authentication services
for the medical application with multi-tenancy support.
"""

__version__ = "1.0.0"
__author__ = "Medical App Team"
__description__ = "User management microservice with FastAPI and PostgreSQL"

# Import main components for easier access
from app.main import app
from app.config import config
from app.database import db
from app.user_service import user_service
from app.crud import user_crud

# Optional: Initialize package-level variables
package_initialized = False

def initialize_package():
    """Initialize package components"""
    global package_initialized