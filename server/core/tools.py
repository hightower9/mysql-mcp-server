"""MCP tool definitions for MySQL operations."""

import logging
from typing import Any, Dict, Optional
from mcp.server.fastmcp import FastMCP, Context

from server.config import db_manager, settings

logger = logging.getLogger(__name__)


def register_tools(mcp: FastMCP) -> None:
    """Register all MCP tools."""
    
    @mcp.tool()
    async def execute_query(
        query: str,
        ctx: Context,
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Execute a SQL query on the MySQL database.
        
        Args:
            query: SQL query to execute (SELECT, INSERT, UPDATE, DELETE)
            limit: Maximum number of rows to return (default: configured max)
            
        Returns:
            Query results or execution status
            
        Examples:
            - SELECT * FROM users WHERE age > 25
            - INSERT INTO users (name, email) VALUES ('John', 'john@example.com')
            - UPDATE users SET status = 'active' WHERE id = 1
            - DELETE FROM users WHERE id = 5
        """
        await ctx.info(f"Executing query: {query[:100]}...")
        
        result = await db_manager.execute_query(query, limit=limit)
        
        if result.get("success"):
            await ctx.info(f"Query executed successfully")
            if result.get("data"):
                await ctx.info(f"Returned {result['row_count']} rows")
        else:
            await ctx.error(f"Query failed: {result.get('error')}")
        
        return result
    
    @mcp.tool()
    async def list_tables(ctx: Context) -> Dict[str, Any]:
        """
        List all tables in the current MySQL database.
        
        Returns:
            List of table names with count
            
        Examples:
            - Get all table names in the database
        """
        await ctx.info("Fetching table list...")
        
        tables = await db_manager.list_tables()
        
        await ctx.info(f"Found {len(tables)} tables")
        
        return {
            "success": True,
            "tables": tables,
            "count": len(tables)
        }
    
    @mcp.tool()
    async def describe_table(table_name: str, ctx: Context) -> Dict[str, Any]:
        """
        Get detailed schema information for a specific table.
        
        Args:
            table_name: Name of the table to describe
            
        Returns:
            Table schema including columns, types, constraints, and indexes
            
        Examples:
            - describe_table("users")
            - describe_table("orders")
        """
        await ctx.info(f"Describing table: {table_name}")
        
        result = await db_manager.describe_table(table_name)
        
        if "error" not in result:
            await ctx.info(f"Retrieved schema for table: {table_name}")
            return {
                "success": True,
                **result
            }
        else:
            await ctx.error(f"Failed to describe table: {result['error']}")
            return {
                "success": False,
                "error": result["error"]
            }
    
    @mcp.tool()
    async def get_table_info(table_name: str, ctx: Context) -> Dict[str, Any]:
        """
        Get summary information about a table including row count and schema.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Table information including row count and basic schema
            
        Examples:
            - get_table_info("products")
        """
        await ctx.info(f"Getting info for table: {table_name}")
        
        # Get schema
        schema = await db_manager.describe_table(table_name)
        
        if "error" in schema:
            return {
                "success": False,
                "error": schema["error"]
            }
        
        # Get row count
        row_count = await db_manager.get_table_row_count(table_name)
        
        return {
            "success": True,
            "table_name": table_name,
            "row_count": row_count,
            "column_count": len(schema.get("columns", [])),
            "columns": [col["name"] for col in schema.get("columns", [])],
            "has_primary_key": len(schema.get("primary_key", [])) > 0
        }
    
    @mcp.tool()
    async def search_tables(
        keyword: str,
        ctx: Context
    ) -> Dict[str, Any]:
        """
        Search for tables by name containing a keyword.
        
        Args:
            keyword: Search keyword (case-insensitive)
            
        Returns:
            List of matching table names
            
        Examples:
            - search_tables("user")
            - search_tables("product")
        """
        await ctx.info(f"Searching for tables with keyword: {keyword}")
        
        tables = await db_manager.list_tables()
        matching = [t for t in tables if keyword.lower() in t.lower()]
        
        await ctx.info(f"Found {len(matching)} matching tables")
        
        return {
            "success": True,
            "keyword": keyword,
            "matches": matching,
            "count": len(matching)
        }
    
    @mcp.tool()
    async def get_database_stats(ctx: Context) -> Dict[str, Any]:
        """
        Get overall database statistics.
        
        Returns:
            Database statistics including table count and configuration
            
        Examples:
            - Get database overview
        """
        await ctx.info("Gathering database statistics...")
        
        tables = await db_manager.list_tables()
        
        # Get total rows across all tables
        total_rows = 0
        table_sizes = []
        
        for table in tables[:20]:  # Limit to first 20 tables for performance
            row_count = await db_manager.get_table_row_count(table)
            total_rows += row_count
            table_sizes.append({
                "table": table,
                "rows": row_count
            })
        
        # Sort by size
        table_sizes.sort(key=lambda x: x["rows"], reverse=True)
        
        return {
            "success": True,
            "database": settings.mysql_database,
            "host": settings.mysql_host,
            "table_count": len(tables),
            "total_rows_sampled": total_rows,
            "largest_tables": table_sizes[:10],
            "read_only_mode": settings.enable_read_only,
            "write_enabled": settings.enable_write_operations,
            "ddl_enabled": settings.enable_ddl_operations
        }
    
    logger.info("MySQL MCP tools registered successfully")