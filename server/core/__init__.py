"""Core package for the MySQL MCP Server.

This package serves as a central import hub for the server’s core functionality:
- register_prompts: Registers system and user prompts
- register_resources: Initializes and manages application resources
- register_tools: Loads and configures available tools
"""

from .prompts import register_prompts
from .resources import register_resources
from .tools import register_tools

__version__ = "1.0.0"
__all__ = ["register_prompts", "register_resources", "register_tools"]