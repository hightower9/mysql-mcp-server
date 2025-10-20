"""Config package for the MySQL MCP Server.

This package serves as a central import hub for key components:
- settings: Configuration management
- db_manager: Database connection manager
"""

from .database import db_manager
from .settings import settings

__version__ = "1.0.0"
__all__ = ["settings", "db_manager"]