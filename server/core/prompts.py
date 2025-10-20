"""MCP prompt definitions for guided database interactions."""

import logging
from mcp.server.fastmcp import FastMCP
from mcp.types import PromptMessage, TextContent

from server.config import db_manager, settings

logger = logging.getLogger(__name__)


def register_prompts(mcp: FastMCP) -> None:
    """Register all MCP prompts."""
    
    @mcp.prompt()
    async def analyze_table(table_name: str) -> list[PromptMessage]:
        """
        Generate a prompt for analyzing a database table.
        
        Args:
            table_name: Name of the table to analyze
            
        Returns:
            Prompt messages for table analysis
        """
        logger.info(f"Generating analysis prompt for table: {table_name}")
        
        # Get table schema
        schema = await db_manager.describe_table(table_name)
        
        if "error" in schema:
            return [
                PromptMessage(
                    role="user",
                    content=TextContent(
                        type="text",
                        text=f"Error: {schema['error']}"
                    )
                )
            ]
        
        # Get sample data
        query = f"SELECT * FROM {table_name} LIMIT 5"
        sample_data = await db_manager.execute_query(query, limit=5)
        
        # Build analysis prompt
        prompt_text = f"""Please analyze the following MySQL table:

            Table: {table_name}

            Schema:
            Columns: {', '.join([f"{col['name']} ({col['type']})" for col in schema['columns']])}
            Primary Key: {', '.join(schema['primary_key']) if schema['primary_key'] else 'None'}
            Foreign Keys: {len(schema['foreign_keys'])} defined
            Indexes: {len(schema['indexes'])} defined

            Sample Data (first 5 rows):
            {sample_data.get('data', [])}

            Please provide:
            1. An overview of the table's purpose based on its structure
            2. Data quality observations
            3. Potential optimization suggestions
            4. Common query patterns that would be useful for this table"""
        
        return [
            PromptMessage(
                role="user",
                content=TextContent(
                    type="text",
                    text=prompt_text
                )
            )
        ]
    
    @mcp.prompt()
    async def generate_query(description: str) -> list[PromptMessage]:
        """
        Generate a prompt for creating SQL queries from natural language.
        
        Args:
            description: Natural language description of the desired query
            
        Returns:
            Prompt messages for query generation
        """
        logger.info("Generating query creation prompt")
        
        # Get database schema
        tables = await db_manager.list_tables()
        
        prompt_text = f"""Generate a MySQL query based on the following request:

            Request: {description}

            Available tables in database '{settings.mysql_database}':
            {', '.join(tables)}

            Please:
            1. Generate a safe, optimized SQL query
            2. Explain what the query does
            3. Suggest any indexes that might improve performance
            4. Note any assumptions made

            Constraints:
            - Read-only mode: {settings.enable_read_only}
            - Write operations enabled: {settings.enable_write_operations}
            - DDL operations enabled: {settings.enable_ddl_operations}"""
        
        return [
            PromptMessage(
                role="user",
                content=TextContent(
                    type="text",
                    text=prompt_text
                )
            )
        ]
    
    @mcp.prompt()
    async def optimize_query(query: str) -> list[PromptMessage]:
        """
        Generate a prompt for optimizing an SQL query.
        
        Args:
            query: SQL query to optimize
            
        Returns:
            Prompt messages for query optimization
        """
        logger.info("Generating query optimization prompt")
        
        prompt_text = f"""Please analyze and optimize the following MySQL query:

            Original Query:
            {query}

            Database: {settings.mysql_database}

            Please provide:
            1. Analysis of the current query
            2. Potential performance issues
            3. Optimized version of the query
            4. Recommended indexes
            5. Expected performance improvement
            6. Any alternative approaches"""
        
        return [
            PromptMessage(
                role="user",
                content=TextContent(
                    type="text",
                    text=prompt_text
                )
            )
        ]
    
    @mcp.prompt()
    async def database_migration(from_structure: str, to_structure: str) -> list[PromptMessage]:
        """
        Generate a prompt for database migration planning.
        
        Args:
            from_structure: Current database structure description
            to_structure: Desired database structure description
            
        Returns:
            Prompt messages for migration planning
        """
        logger.info("Generating migration planning prompt")
        
        prompt_text = f"""Plan a database migration for MySQL database '{settings.mysql_database}':

            Current Structure:
            {from_structure}

            Desired Structure:
            {to_structure}

            Please provide:
            1. Step-by-step migration plan
            2. SQL statements required (CREATE, ALTER, etc.)
            3. Data migration strategy
            4. Rollback plan
            5. Risk assessment
            6. Estimated downtime

            Note: DDL operations are {'ENABLED' if settings.enable_ddl_operations else 'DISABLED'} in current configuration."""
        
        return [
            PromptMessage(
                role="user",
                content=TextContent(
                    type="text",
                    text=prompt_text
                )
            )
        ]
    
    logger.info("MySQL MCP prompts registered successfully")