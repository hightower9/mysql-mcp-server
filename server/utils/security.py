"""Security utilities for SQL validation and sanitization."""

import re
from typing import Tuple
from enum import Enum


class QueryType(Enum):
    """SQL query types."""
    SELECT = "SELECT"
    INSERT = "INSERT"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    DDL = "DDL"  # CREATE, ALTER, DROP, TRUNCATE
    UNKNOWN = "UNKNOWN"


class SecurityValidator:
    """Validates and sanitizes SQL queries."""
    
    # Dangerous keywords that should be restricted
    DANGEROUS_KEYWORDS = [
        "GRANT", "REVOKE", "LOAD_FILE", "INTO OUTFILE", "INTO DUMPFILE",
        "LOAD DATA", "SYSTEM", "EXEC", "EXECUTE", "SHUTDOWN"
    ]
    
    # DDL keywords
    DDL_KEYWORDS = [
        "CREATE", "ALTER", "DROP", "TRUNCATE", "RENAME"
    ]
    
    # DML keywords
    DML_KEYWORDS = {
        "SELECT": QueryType.SELECT,
        "INSERT": QueryType.INSERT,
        "UPDATE": QueryType.UPDATE,
        "DELETE": QueryType.DELETE,
    }
    
    @staticmethod
    def detect_query_type(query: str) -> QueryType:
        """Detect the type of SQL query."""
        query_clean = query.strip().upper()
        
        # Check for DDL
        for keyword in SecurityValidator.DDL_KEYWORDS:
            if query_clean.startswith(keyword):
                return QueryType.DDL
        
        # Check for DML
        for keyword, query_type in SecurityValidator.DML_KEYWORDS.items():
            if query_clean.startswith(keyword):
                return query_type
        
        return QueryType.UNKNOWN
    
    @staticmethod
    def validate_query(
        query: str,
        allow_write: bool = True,
        allow_ddl: bool = False
    ) -> Tuple[bool, str]:
        """
        Validate SQL query against security rules.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not query or not query.strip():
            return False, "Query cannot be empty"
        
        query_upper = query.upper()
        
        # Check for dangerous keywords
        for keyword in SecurityValidator.DANGEROUS_KEYWORDS:
            if keyword in query_upper:
                return False, f"Dangerous keyword detected: {keyword}"
        
        # Detect query type
        query_type = SecurityValidator.detect_query_type(query)
        
        # Check if unknown query type
        if query_type == QueryType.UNKNOWN:
            return False, "Unable to determine query type. Query may be invalid."
        
        # Check DDL permissions
        if query_type == QueryType.DDL and not allow_ddl:
            return False, "DDL operations are not allowed"
        
        # Check write permissions
        if query_type in [QueryType.INSERT, QueryType.UPDATE, QueryType.DELETE]:
            if not allow_write:
                return False, f"{query_type.value} operations are not allowed in read-only mode"
            
            # Additional safety check for DELETE/UPDATE without WHERE clause
            if query_type in [QueryType.DELETE, QueryType.UPDATE]:
                if not SecurityValidator._has_where_clause(query):
                    return False, (
                        f"{query_type.value} without WHERE clause is dangerous. "
                        "Please add a WHERE condition."
                    )
        
        # Check for multiple statements (SQL injection attempt)
        if SecurityValidator._has_multiple_statements(query):
            return False, "Multiple SQL statements are not allowed"
        
        return True, ""
    
    @staticmethod
    def _has_where_clause(query: str) -> bool:
        """Check if query has a WHERE clause."""
        # Simple check for WHERE keyword
        # This is a basic check; more sophisticated parsing could be added
        pattern = r'\bWHERE\b'
        return bool(re.search(pattern, query, re.IGNORECASE))
    
    @staticmethod
    def _has_multiple_statements(query: str) -> bool:
        """Check if query contains multiple statements."""
        # Remove string literals to avoid false positives
        query_clean = re.sub(r"'[^']*'", "", query)
        query_clean = re.sub(r'"[^"]*"', "", query_clean)
        
        # Check for semicolons (indicating multiple statements)
        semicolons = query_clean.count(';')
        
        # Allow one semicolon at the end
        if semicolons == 1 and query_clean.strip().endswith(';'):
            return False
        
        return semicolons > 0
    
    @staticmethod
    def sanitize_table_name(table_name: str) -> str:
        """
        Sanitize table name to prevent SQL injection.
        Only allows alphanumeric characters, underscores, and dots.
        """
        if not re.match(r'^[a-zA-Z0-9_.]+$', table_name):
            raise ValueError(
                f"Invalid table name: {table_name}. "
                "Only alphanumeric characters, underscores, and dots are allowed."
            )
        return table_name
    
    @staticmethod
    def sanitize_column_name(column_name: str) -> str:
        """
        Sanitize column name to prevent SQL injection.
        Only allows alphanumeric characters and underscores.
        """
        if not re.match(r'^[a-zA-Z0-9_]+$', column_name):
            raise ValueError(
                f"Invalid column name: {column_name}. "
                "Only alphanumeric characters and underscores are allowed."
            )
        return column_name
    
    @staticmethod
    def get_safe_limit(limit: int, max_limit: int = 1000) -> int:
        """Ensure limit is within safe bounds."""
        if limit < 1:
            return max_limit
        return min(limit, max_limit)