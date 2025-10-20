"""Configuration management for MySQL MCP Server."""

import logging
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with validation."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Database Configuration
    mysql_host: str = Field(default="localhost", description="MySQL host")
    mysql_port: int = Field(default=3306, ge=1, le=65535, description="MySQL port")
    mysql_user: str = Field(..., description="MySQL username")
    mysql_password: str = Field(..., description="MySQL password")
    mysql_database: str = Field(..., description="MySQL database name")
    mysql_charset: str = Field(default="utf8mb4", description="MySQL charset")
    
    # Connection Pool Settings
    pool_size: int = Field(default=5, ge=1, le=100, description="Connection pool size")
    pool_recycle: int = Field(default=3600, ge=300, description="Pool recycle time in seconds")
    pool_timeout: int = Field(default=30, ge=5, description="Pool connection timeout")
    max_overflow: int = Field(default=10, ge=0, description="Max overflow connections")
    
    # Security Settings
    enable_read_only: bool = Field(default=True, description="Enable read-only mode")
    enable_write_operations: bool = Field(default=False, description="Enable write operations")
    enable_ddl_operations: bool = Field(default=False, description="Enable DDL operations")
    max_query_results: int = Field(default=1000, ge=1, description="Max rows per query")
    query_timeout: int = Field(default=30, ge=1, description="Query timeout in seconds")
    
    # MCP Server Settings
    server_name: str = Field(default="mysql-mcp-server", description="Server name")
    server_version: str = Field(default="1.0.0", description="Server version")
    log_level: str = Field(default="INFO", description="Logging level")
    
    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        valid_levels = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"Log level must be one of {valid_levels}")
        return v_upper
    
    def get_database_url(self) -> str:
        """Get SQLAlchemy database URL."""
        url = (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            f"?charset={self.mysql_charset}"
        )
            
        return url
    
    def setup_logging(self) -> None:
        """Configure logging."""
        logging.basicConfig(
            level=getattr(logging, self.log_level),
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            handlers=[logging.StreamHandler()]
        )


# Global settings instance
settings = Settings()