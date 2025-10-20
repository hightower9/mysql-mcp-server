"""Main MCP server implementation for MySQL."""

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from dataclasses import dataclass
from mcp.server.fastmcp import FastMCP

from .config import settings, db_manager
from .core import register_tools, register_resources, register_prompts

logger = logging.getLogger(__name__)

@dataclass
class AppContext:
    """Application context with database manager."""
    db_connected: bool = False


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    """
    Manage application lifecycle with startup and shutdown.
    
    This replaces the old on_startup/on_shutdown decorators.
    Code before yield runs at startup, code after yield runs at shutdown.
    """
    # Setup logging first
    settings.setup_logging()
    logger.info(f"Initializing {settings.server_name} v{settings.server_version}")
    
    # Startup
    logger.info("Starting MySQL MCP Server...")
    logger.info("=" * 70)
    
    context = AppContext()
    
    try:
        # Connect to database
        await db_manager.connect()
        context.db_connected = True
        
        # Log configuration
        logger.info("Server Configuration:")
        logger.info(f"  Database: {settings.mysql_database}")
        logger.info(f"  Host: {settings.mysql_host}:{settings.mysql_port}")
        logger.info(f"  Read-only mode: {settings.enable_read_only}")
        logger.info(f"  Write operations: {settings.enable_write_operations}")
        logger.info(f"  DDL operations: {settings.enable_ddl_operations}")
        logger.info(f"  Max query results: {settings.max_query_results}")
        logger.info(f"  Query timeout: {settings.query_timeout}s")
        logger.info(f"  Pool size: {settings.pool_size}")
        logger.info(f"  Max overflow: {settings.max_overflow}")
        logger.info("=" * 70)
        logger.info("✓ MySQL MCP Server started successfully")
        
        # Yield control back to FastMCP (server runs here)
        yield context
        
    except Exception as e:
        logger.error(f"✗ Failed to start server: {e}", exc_info=True)
        raise
    
    finally:
        # Shutdown (runs when server stops)
        logger.info("=" * 70)
        logger.info("Shutting down MySQL MCP Server...")
        
        if context.db_connected:
            try:
                await db_manager.disconnect()
                logger.info("Database disconnected")
            except Exception as e:
                logger.error(f"Error during shutdown: {e}", exc_info=True)
        
        logger.info("✓ MySQL MCP Server shut down successfully")
        logger.info("=" * 70)


# Create FastMCP instance with lifespan
mcp = FastMCP(
    name=settings.server_name,
    lifespan=app_lifespan
)


# Register all capabilities
logger.info("Registering MCP capabilities...")

try:
    # Register tools
    register_tools(mcp)
    logger.info("  ✓ Tools registered")
    
    # Register resources
    register_resources(mcp)
    logger.info("  ✓ Resources registered")
    
    # Register prompts
    register_prompts(mcp)
    logger.info("  ✓ Prompts registered")
    
    logger.info("All capabilities registered")
    
except Exception as e:
    logger.error(f"✗ Failed to register capabilities: {e}", exc_info=True)
    raise


def main() -> None:
    """Main entry point for the MCP server."""
    try:
        logger.info("=" * 70)
        logger.info("🚀 Server is ready to accept connections")
        logger.info("=" * 70)
        
        # Run the MCP server (this blocks until shutdown)
        mcp.run()
        
    except KeyboardInterrupt:
        logger.info("\n⚠️  Server interrupted by user")
    except Exception as e:
        logger.error(f"❌ Server error: {e}", exc_info=True)
        raise


if __name__ == "__main__":
    main()