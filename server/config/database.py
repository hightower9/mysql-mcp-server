"""Database connection and management."""

import logging
from typing import Any, Dict, List, Optional
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine
from sqlalchemy import text, inspect
from sqlalchemy.pool import AsyncAdaptedQueuePool
from sqlalchemy.exc import SQLAlchemyError

from .settings import settings
from server.utils import SecurityValidator

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database connections and queries."""
    
    def __init__(self):
        """Initialize database manager."""
        self._engine: Optional[AsyncEngine] = None
        self._validator = SecurityValidator()
        self._connected = False
    
    async def connect(self) -> None:
        """
        Create database engine with connection pooling.
        
        Uses async engine with proper pooling configuration for production use.
        """
        if self._connected and self._engine:
            logger.info("Database already connected")
            return
        
        try:
            logger.info("Creating database connection...")

            self._engine = create_async_engine(
                settings.get_database_url(),
                poolclass=AsyncAdaptedQueuePool,
                pool_size=settings.pool_size,
                max_overflow=settings.max_overflow,
                pool_recycle=settings.pool_recycle,
                pool_timeout=settings.pool_timeout,
                pool_pre_ping=True,  # Verify connections before using
                echo=settings.log_level == "DEBUG",
            )
            
            # Test connection
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            
            self._connected = True

            logger.info(
                f"Connected to MySQL database: {settings.mysql_database} "
                f"at {settings.mysql_host}:{settings.mysql_port}"
            )
        except SQLAlchemyError as e:
            logger.error(f"Failed to connect to database: {e}")
            self._connected = False
            raise
    
    async def disconnect(self) -> None:
        """Close database connections."""
        if self._engine:
            await self._engine.dispose()
            self._connected = False
            logger.info("Database connections closed")

    def is_connected(self) -> bool:
        """Check if database is connected."""
        return self._connected and self._engine is not None
    
    @property
    def engine(self) -> AsyncEngine:
        """Get database engine."""
        if not self._engine or not self._connected:
            raise RuntimeError("Database not connected. Call connect() first.")
        return self._engine
    
    async def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Execute SQL query with validation and safety checks.
        
        Args:
            query: SQL query string
            params: Optional query parameters for prepared statements
            limit: Maximum number of rows to return
            
        Returns:
            Dictionary containing:
            - success: bool - Whether query executed successfully
            - data: List[Dict] - Query results (for SELECT)
            - columns: List[str] - Column names (for SELECT)
            - row_count: int - Number of rows returned/affected
            - rows_affected: int - Rows modified (for INSERT/UPDATE/DELETE)
            - truncated: bool - Whether results were limited
            - error: str - Error message (if success is False)
        """

        if not self.is_connected():
            return {
                "success": False,
                "error": "Database not connected. Call connect() first.",
                "rows_affected": 0
            }
        
        # Validate query
        is_valid, error_msg = self._validator.validate_query(
            query,
            allow_write=settings.enable_write_operations,
            allow_ddl=settings.enable_ddl_operations
        )
        
        if not is_valid:
            logger.warning(f"Query validation failed: {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "rows_affected": 0
            }
        
        try:
            async with self.engine.connect() as conn:
                # Set query timeout
                await conn.execute(text(f"SET SESSION MAX_EXECUTION_TIME={settings.query_timeout * 1000}"))
                
                # Execute query
                if params:
                    result = await conn.execute(text(query), params)
                else:
                    result = await conn.execute(text(query))
                
                # Handle SELECT queries
                if result.returns_rows:
                    rows = result.fetchall()
                    
                    # Apply limit
                    effective_limit = self._validator.get_safe_limit(
                        limit or settings.max_query_results,
                        settings.max_query_results
                    )
                    rows = rows[:effective_limit]
                    
                    # Convert to dictionaries
                    columns = list(result.keys())
                    data = [dict(zip(columns, row)) for row in rows]
                    
                    return {
                        "success": True,
                        "data": data,
                        "columns": columns,
                        "row_count": len(data),
                        "truncated": len(rows) >= effective_limit
                    }
                else:
                    # Handle INSERT, UPDATE, DELETE
                    await conn.commit()
                    return {
                        "success": True,
                        "rows_affected": result.rowcount,
                        "message": f"Query executed successfully. Rows affected: {result.rowcount}"
                    }
                    
        except SQLAlchemyError as e:
            logger.error(f"Query execution error: {e}")
            return {
                "success": False,
                "error": str(e),
                "rows_affected": 0
            }
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg,
                "rows_affected": 0
            }
    
    async def list_tables(self) -> List[str]:
        """
        List all tables in the database.
        
        Returns:
            List of table names, sorted alphabetically
        """
        if not self.is_connected():
            logger.error("Cannot list tables: database not connected")
            return []
        
        try:
            async with self.engine.connect() as conn:
                # Get table names using SQLAlchemy inspector
                def _get_tables(sync_conn):
                    inspector = inspect(sync_conn)
                    return inspector.get_table_names()
                
                tables = await conn.run_sync(_get_tables)
                
            logger.info(f"Found {len(tables)} tables")
            return sorted(tables)
        except SQLAlchemyError as e:
            logger.error(f"Error listing tables: {e}")
            return []
    
    async def describe_table(self, table_name: str) -> Dict[str, Any]:
        """
        Get comprehensive table schema information.
        
        Args:
            table_name: Name of the table to describe
            
        Returns:
            Dictionary containing:
            - table_name: str
            - columns: List of column definitions
            - primary_key: List of primary key columns
            - foreign_keys: List of foreign key constraints
            - indexes: List of indexes
            - error: str (if error occurred)
        """
        if not self.is_connected():
            return {"error": "Database not connected. Call connect() first."}
        
        try:
            # Sanitize table name
            table_name = self._validator.sanitize_table_name(table_name)
            
            async with self.engine.connect() as conn:
                def _describe(sync_conn):
                    inspector = inspect(sync_conn)
                    
                    # Get columns
                    columns = inspector.get_columns(table_name)
                    
                    # Get primary keys
                    pk = inspector.get_pk_constraint(table_name)
                    
                    # Get foreign keys
                    fks = inspector.get_foreign_keys(table_name)
                    
                    # Get indexes
                    indexes = inspector.get_indexes(table_name)
                    
                    return {
                        "table_name": table_name,
                        "columns": [
                            {
                                "name": col["name"],
                                "type": str(col["type"]),
                                "nullable": col["nullable"],
                                "default": col.get("default"),
                                "autoincrement": col.get("autoincrement", False)
                            }
                            for col in columns
                        ],
                        "primary_key": pk.get("constrained_columns", []),
                        "foreign_keys": [
                            {
                                "columns": fk["constrained_columns"],
                                "referred_table": fk["referred_table"],
                                "referred_columns": fk["referred_columns"]
                            }
                            for fk in fks
                        ],
                        "indexes": [
                            {
                                "name": idx["name"],
                                "columns": idx["column_names"],
                                "unique": idx["unique"]
                            }
                            for idx in indexes
                        ]
                    }
                
                return await conn.run_sync(_describe)
        except ValueError as e:
            logger.error(f"Invalid table name: {e}")
            return {"error": str(e)}
        except SQLAlchemyError as e:
            logger.error(f"Error describing table {table_name}: {e}")
            return {"error": str(e)}
    
    async def get_table_row_count(self, table_name: str) -> int:
        """
        Get total row count for a table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Number of rows in the table (0 if error)
        """
        if not self.is_connected():
            logger.error("Cannot count rows: database not connected")
            return 0
        
        try:
            table_name = self._validator.sanitize_table_name(table_name)
            query = f"SELECT COUNT(*) as count FROM {table_name}"
            result = await self.execute_query(query)
            
            if result["success"] and result.get("data"):
                return result["data"][0]["count"]
            return 0
        except Exception as e:
            logger.error(f"Error counting rows in {table_name}: {e}")
            return 0


# Global database manager instance
db_manager = DatabaseManager()