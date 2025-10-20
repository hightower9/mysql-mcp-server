"""Utility functions for MySQL MCP Server."""

import re
from typing import Any, Dict
from datetime import datetime, date


def format_query_result(result: Dict[str, Any]) -> str:
    """
    Format query results for display.
    
    Args:
        result: Query result dictionary
        
    Returns:
        Formatted string representation
    """
    if not result.get("success"):
        return f"Error: {result.get('error', 'Unknown error')}"
    
    if result.get("data"):
        # Format as table
        data = result["data"]
        if not data:
            return "No results found"
        
        columns = result.get("columns", [])
        lines = []
        
        # Header
        lines.append(" | ".join(columns))
        lines.append("-" * (len(lines[0])))
        
        # Rows
        for row in data:
            lines.append(" | ".join(str(row.get(col, "NULL")) for col in columns))
        
        # Add truncation notice if applicable
        if result.get("truncated"):
            lines.append(f"\n(Results truncated to {len(data)} rows)")
        
        return "\n".join(lines)
    else:
        return result.get("message", "Query executed successfully")


def sanitize_sql_identifier(identifier: str) -> str:
    """
    Sanitize SQL identifier (table/column name).
    
    Args:
        identifier: Raw identifier
        
    Returns:
        Sanitized identifier
    """
    # Remove backticks and quotes
    identifier = identifier.strip('`"\'')
    
    # Only allow alphanumeric, underscore, and dot
    if not re.match(r'^[a-zA-Z0-9_.]+$', identifier):
        raise ValueError(f"Invalid identifier: {identifier}")
    
    return identifier


def format_table_schema(schema: Dict[str, Any]) -> str:
    """
    Format table schema for display.
    
    Args:
        schema: Table schema dictionary
        
    Returns:
        Formatted schema string
    """
    if "error" in schema:
        return f"Error: {schema['error']}"
    
    lines = [f"Table: {schema['table_name']}", ""]
    
    # Columns
    lines.append("Columns:")
    for col in schema.get("columns", []):
        nullable = "NULL" if col["nullable"] else "NOT NULL"
        default = f" DEFAULT {col['default']}" if col.get("default") else ""
        auto = " AUTO_INCREMENT" if col.get("autoincrement") else ""
        lines.append(f"  - {col['name']}: {col['type']} {nullable}{default}{auto}")
    
    lines.append("")
    
    # Primary key
    pk = schema.get("primary_key", [])
    if pk:
        lines.append(f"Primary Key: {', '.join(pk)}")
        lines.append("")
    
    # Foreign keys
    fks = schema.get("foreign_keys", [])
    if fks:
        lines.append("Foreign Keys:")
        for fk in fks:
            lines.append(
                f"  - {', '.join(fk['columns'])} -> "
                f"{fk['referred_table']}({', '.join(fk['referred_columns'])})"
            )
        lines.append("")
    
    # Indexes
    indexes = schema.get("indexes", [])
    if indexes:
        lines.append("Indexes:")
        for idx in indexes:
            unique = "UNIQUE " if idx["unique"] else ""
            lines.append(f"  - {unique}{idx['name']}: {', '.join(idx['columns'])}")
    
    return "\n".join(lines)


def json_serializer(obj: Any) -> str:
    """
    Custom JSON serializer for special types.
    
    Args:
        obj: Object to serialize
        
    Returns:
        JSON string representation
    """
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    elif isinstance(obj, bytes):
        return obj.decode('utf-8', errors='ignore')
    return str(obj)


def parse_connection_string(connection_string: str) -> Dict[str, Any]:
    """
    Parse MySQL connection string.
    
    Args:
        connection_string: MySQL connection string
        
    Returns:
        Dictionary with connection parameters
    """
    pattern = r'mysql://(?P<user>[^:]+):(?P<password>[^@]+)@(?P<host>[^:]+):(?P<port>\d+)/(?P<database>\w+)'
    match = re.match(pattern, connection_string)
    
    if not match:
        raise ValueError("Invalid connection string format")
    
    return {
        "user": match.group("user"),
        "password": match.group("password"),
        "host": match.group("host"),
        "port": int(match.group("port")),
        "database": match.group("database")
    }


def build_where_clause(conditions: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
    """
    Build WHERE clause from conditions dictionary.
    
    Args:
        conditions: Dictionary of column: value pairs
        
    Returns:
        Tuple of (where_clause, parameters)
    """
    if not conditions:
        return "", {}
    
    clauses = []
    params = {}
    
    for i, (column, value) in enumerate(conditions.items()):
        param_name = f"param_{i}"
        clauses.append(f"{column} = :{param_name}")
        params[param_name] = value
    
    where_clause = " AND ".join(clauses)
    return f"WHERE {where_clause}", params


def estimate_query_cost(query: str) -> str:
    """
    Provide a simple estimate of query complexity.
    
    Args:
        query: SQL query
        
    Returns:
        Cost estimate description
    """
    query_upper = query.upper()
    
    # Count operations
    joins = query_upper.count("JOIN")
    subqueries = query_upper.count("SELECT") - 1  # Subtract main query
    aggregates = sum([
        query_upper.count(func) 
        for func in ["COUNT(", "SUM(", "AVG(", "MAX(", "MIN("]
    ])
    
    score = joins * 2 + subqueries * 3 + aggregates
    
    if score == 0:
        return "Low - Simple query"
    elif score < 5:
        return "Medium - Moderate complexity"
    else:
        return "High - Complex query with multiple operations"