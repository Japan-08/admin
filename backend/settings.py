"""
Application settings and configuration for the RAGSuite Crawl subsystem.
"""
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database settings
    database_url: str = Field(
        default="postgresql://ragsuites:nitsan123@localhost:5432/ragsuite_db",
        description="PostgreSQL database URL"
    )
    
    # Redis settings
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis URL for job queue"
    )
    
    # Application settings
    app_name: str = "RAGSuite Crawl API"
    app_version: str = "1.0.0"
    debug: bool = False
    
    # API settings
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8501"]
    
    # Crawler settings
    default_user_agent: str = "RAGSuite-Crawler/1.0"
    default_timeout: int = 30
    max_concurrent_requests: int = 10
    request_delay: float = 1.0  # seconds between requests
    
    # Performance settings
    target_pages_per_minute: int = 10
    max_pages_per_job: int = 1000
    headless_timeout: int = 3  # seconds for headless rendering
    
    # Security settings
    respect_robots_txt: bool = True
    max_redirects: int = 5
    
    # Logging settings
    log_level: str = "INFO"
    log_format: str = "json"
    
    # File paths
    data_dir: str = "./data"
    logs_dir: str = "./logs"
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


# Global settings instance
settings = Settings()


def get_database_url() -> str:
    """Get the database URL from settings."""
    return settings.database_url


def get_redis_url() -> str:
    """Get the Redis URL from settings."""
    return settings.redis_url


def is_debug() -> bool:
    """Check if debug mode is enabled."""
    return settings.debug


def get_log_level() -> str:
    """Get the logging level."""
    return settings.log_level
