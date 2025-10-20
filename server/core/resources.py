"""MCP resource definitions for exposing database metadata."""

import logging
import json
from mcp.server.fastmcp import FastMCP

from server.config import db_manager, settings

logger = logging.getLogger(__name__)


def register_resources(mcp: FastMCP) -> None:
    """
    Register all MCP resources.
    
    Resources provide read-only access to database metadata and structure.
    They are automatically exposed to MCP clients for context gathering.
    """
    
    @mcp.resource("mysql://schema")
    async def get_database_schema() -> str:
        """
        Get the complete database schema.
        
        Returns JSON containing all tables with their full schema information.
        This is useful for LLMs to understand the database structure.
        """
        logger.info("Fetching database schema resource")
        
        try:
            tables = await db_manager.list_tables()
            schema_data = {
                "database": settings.mysql_database,
                "host": settings.mysql_host,
                "table_count": len(tables),
                "tables": []
            }
            
            for table in tables:
                table_info = await db_manager.describe_table(table)
                if "error" not in table_info:
                    # Add row count
                    row_count = await db_manager.get_table_row_count(table)
                    table_info["row_count"] = row_count
                    schema_data["tables"].append(table_info)
            
            return json.dumps(schema_data, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error fetching schema: {e}")
            return json.dumps({"error": str(e)}, indent=2)
    
    @mcp.resource("mysql://tables/{table_name}")
    async def get_table_schema(table_name: str) -> str:
        """
        Get detailed schema for a specific table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            JSON containing table structure, columns, keys, and indexes
        """
        logger.info(f"Fetching schema for table: {table_name}")
        
        try:
            table_info = await db_manager.describe_table(table_name)
            
            if "error" in table_info:
                return json.dumps({
                    "error": table_info["error"]
                }, indent=2)
            
            # Add row count
            row_count = await db_manager.get_table_row_count(table_name)
            table_info["row_count"] = row_count
            
            return json.dumps(table_info, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error fetching table schema: {e}")
            return json.dumps({"error": str(e)}, indent=2)
    
    @mcp.resource("mysql://tables/{table_name}/preview")
    async def get_table_preview(table_name: str) -> str:
        """
        Get a preview of data from a table (first 10 rows).
        
        Useful for understanding the data structure and content.
        
        Args:
            table_name: Name of the table
            
        Returns:
            JSON containing sample rows from the table
        """
        logger.info(f"Fetching preview for table: {table_name}")
        
        try:
            # Sanitize table name
            from server.utils.security import SecurityValidator
            validator = SecurityValidator()
            safe_table_name = validator.sanitize_table_name(table_name)
            
            query = f"SELECT * FROM {safe_table_name} LIMIT 10"
            result = await db_manager.execute_query(query, limit=10)
            
            return json.dumps(result, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error fetching preview for {table_name}: {e}")
            return json.dumps({
                "error": str(e)
            }, indent=2)
    
    @mcp.resource("mysql://tables/{table_name}/stats")
    async def get_table_stats(table_name: str) -> str:
        """
        Get statistical information about a table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            JSON string containing table statistics
        """
        logger.info(f"Fetching statistics for table: {table_name}")
        
        try:
            from server.utils.security import SecurityValidator
            validator = SecurityValidator()
            safe_table_name = validator.sanitize_table_name(table_name)
            
            # Get table info
            table_info = await db_manager.describe_table(safe_table_name)
            if "error" in table_info:
                return json.dumps({"error": table_info["error"]}, indent=2)
            
            # Get row count
            row_count = await db_manager.get_table_row_count(safe_table_name)
            
            # Calculate approximate size
            size_query = f"""
                SELECT 
                    table_name,
                    ROUND(((data_length + index_length) / 1024 / 1024), 2) AS size_mb,
                    table_rows
                FROM information_schema.TABLES 
                WHERE table_schema = '{settings.mysql_database}' 
                AND table_name = '{safe_table_name}'
            """
            size_result = await db_manager.execute_query(size_query)
            
            stats = {
                "table_name": safe_table_name,
                "row_count": row_count,
                "column_count": len(table_info.get("columns", [])),
                "index_count": len(table_info.get("indexes", [])),
                "has_primary_key": len(table_info.get("primary_key", [])) > 0,
                "foreign_key_count": len(table_info.get("foreign_keys", [])),
            }
            
            if size_result.get("success") and size_result.get("data"):
                stats["size_mb"] = size_result["data"][0].get("size_mb", 0)
            
            return json.dumps(stats, indent=2, default=str)
            
        except Exception as e:
            logger.error(f"Error fetching stats for {table_name}: {e}")
            return json.dumps({"error": str(e)}, indent=2)
    
    @mcp.resource("mysql://query-templates")
    async def get_query_templates() -> str:
        """
        Get common SQL query templates.
        
        Provides ready-to-use query patterns for common operations.
        Useful for LLMs to generate correct SQL queries.
        
        Returns:
            JSON containing query templates and available tables
        """
        logger.info("Fetching query templates")
        
        try:
            tables = await db_manager.list_tables()
            
            templates = {
                "basic_queries": {
                    "select_all": "SELECT * FROM {table_name} LIMIT 100",
                    "count_rows": "SELECT COUNT(*) as total FROM {table_name}",
                    "select_with_condition": "SELECT * FROM {table_name} WHERE {column} = {value}",
                    "select_ordered": "SELECT * FROM {table_name} ORDER BY {column} DESC LIMIT 10",
                    "group_by": "SELECT {column}, COUNT(*) as count FROM {table_name} GROUP BY {column}",
                },
                "aggregate_queries": {
                    "sum": "SELECT SUM({column}) as total FROM {table_name}",
                    "average": "SELECT AVG({column}) as average FROM {table_name}",
                    "min_max": "SELECT MIN({column}) as min, MAX({column}) as max FROM {table_name}",
                    "distinct_count": "SELECT COUNT(DISTINCT {column}) as unique_count FROM {table_name}"
                },
                "join_templates": {
                    "inner_join": "SELECT * FROM {table1} INNER JOIN {table2} ON {table1}.{column} = {table2}.{column}",
                    "left_join": "SELECT * FROM {table1} LEFT JOIN {table2} ON {table1}.{column} = {table2}.{column}",
                },
                "available_tables": tables
            }
            
            return json.dumps(templates, indent=2)
        except Exception as e:
            logger.error(f"Error fetching query templates: {e}")
            return json.dumps({"error": str(e)}, indent=2)
    
    @mcp.resource("mysql://database-info")
    async def get_database_info() -> str:
        """
        Get general information about the database.
        
        Returns:
            JSON string containing database information
        """
        logger.info("Fetching database information")
        
        try:
            tables = await db_manager.list_tables()
            
            # Get database size
            size_query = f"""
                SELECT 
                    ROUND(SUM(data_length + index_length) / 1024 / 1024, 2) AS size_mb
                FROM information_schema.TABLES 
                WHERE table_schema = '{settings.mysql_database}'
            """
            size_result = await db_manager.execute_query(size_query)
            
            # Get total rows
            total_rows = 0
            for table in tables[:50]:  # Limit for performance
                total_rows += await db_manager.get_table_row_count(table)
            
            info = {
                "database_name": settings.mysql_database,
                "host": settings.mysql_host,
                "port": settings.mysql_port,
                "table_count": len(tables),
                "total_rows_sampled": total_rows,
                "database_size_mb": size_result["data"][0]["size_mb"] if size_result.get("success") else 0,
                "configuration": {
                    "read_only_mode": settings.enable_read_only,
                    "write_operations": settings.enable_write_operations,
                    "ddl_operations": settings.enable_ddl_operations,
                    "max_query_results": settings.max_query_results,
                    "query_timeout": settings.query_timeout
                }
            }
            
            return json.dumps(info, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error fetching database info: {e}")
            return json.dumps({"error": str(e)}, indent=2)
    
    logger.info("MySQL MCP resources registered successfully")