"""MySQL MCP Server Package.

This package serves as the root module for the MySQL MCP Server,
initializing and exposing key components for use throughout the project.

Structure:
- core:   Core logic for prompts, resources, and tool registration.
- config: Application configuration and database management.
- utils:  Shared utilities such as security and validation helpers.
- main:   FastAPI application entry point.
"""

from .config import settings, db_manager
from .core import register_prompts, register_resources, register_tools
from .utils import SecurityValidator

__version__ = "1.0.0"
__all__ = [
    "settings",
    "db_manager",
    "register_prompts",
    "register_resources",
    "register_tools",
    "SecurityValidator",
]