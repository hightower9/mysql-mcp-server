"""Utils package for the MySQL MCP Server.

This package provides utility classes and helper functions
used across the server application for common operations.

Includes:
- SecurityValidator: Handles security and validation utilities
"""

from .security import SecurityValidator

__version__ = "1.0.0"
__all__ = ["SecurityValidator"]