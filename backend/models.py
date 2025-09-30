"""
SQLAlchemy ORM models for the RAGSuite Crawl subsystem.
"""
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, JSON, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime
from enum import Enum as PyEnum

Base = declarative_base()


class CrawlCadence(PyEnum):
    """Crawl frequency options."""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"


class CrawlHeadlessMode(PyEnum):
    """Headless browser mode options."""
    ON = "on"
    OFF = "off"
    AUTO = "auto"


class CrawlJobStatus(PyEnum):
    """Crawl job status options."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CrawlTarget(Base):
    """Crawl target configuration."""
    __tablename__ = "crawl_targets"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, index=True)
    base_url = Column(String(2048), nullable=False, index=True)
    depth = Column(Integer, nullable=False, default=1)  # 1-5 range
    cadence = Column(Enum(CrawlCadence), nullable=False, default=CrawlCadence.DAILY)
    respect_robots = Column(Boolean, default=True)
    use_sitemap = Column(Boolean, default=True)
    headless_mode = Column(Enum(CrawlHeadlessMode), default=CrawlHeadlessMode.AUTO)
    
    # Filtering configuration
    allowlist_patterns = Column(JSON, default=list)  # List of regex patterns
    denylist_patterns = Column(JSON, default=list)  # List of regex patterns
    content_types = Column(JSON, default=list)  # Allowed MIME types
    language_detection = Column(Boolean, default=True)
    dedup_enabled = Column(Boolean, default=True)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    is_active = Column(Boolean, default=True)
    
    # User agent and other settings
    user_agent = Column(String(500), default="RAGSuite-Crawler/1.0")
    timeout_seconds = Column(Integer, default=30)
    max_pages = Column(Integer, default=1000)


class CrawlJob(Base):
    """Crawl job execution tracking."""
    __tablename__ = "crawl_jobs"

    id = Column(Integer, primary_key=True, index=True)
    target_id = Column(Integer, nullable=False, index=True)
    status = Column(Enum(CrawlJobStatus), default=CrawlJobStatus.PENDING)
    
    # Job metrics
    pages_fetched = Column(Integer, default=0)
    pages_processed = Column(Integer, default=0)
    pages_failed = Column(Integer, default=0)
    errors_count = Column(Integer, default=0)
    
    # Timing
    started_at = Column(DateTime(timezone=True))
    finished_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Job configuration snapshot
    job_config = Column(JSON)  # Snapshot of target config at job start
    
    # Error tracking
    last_error = Column(Text)
    error_details = Column(JSON, default=list)  # List of error messages
    
    # Performance metrics
    pages_per_minute = Column(Integer, default=0)
    total_duration_seconds = Column(Integer, default=0)
    
    # Incremental crawl support
    is_incremental = Column(Boolean, default=False)
    previous_job_id = Column(Integer)  # Reference to previous job for change detection


class CrawlPage(Base):
    """Individual page crawl results."""
    __tablename__ = "crawl_pages"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, nullable=False, index=True)
    url = Column(String(2048), nullable=False, index=True)
    
    # Content
    title = Column(String(1000))
    content = Column(Text)
    content_hash = Column(String(64), index=True)  # For deduplication
    
    # Metadata
    status_code = Column(Integer)
    content_type = Column(String(100))
    content_length = Column(Integer)
    language = Column(String(10))
    
    # Timing
    fetch_time = Column(DateTime(timezone=True), server_default=func.now())
    processing_time_ms = Column(Integer)
    
    # Links and structure
    internal_links = Column(JSON, default=list)
    external_links = Column(JSON, default=list)
    
    # Change detection
    is_new = Column(Boolean, default=True)
    is_updated = Column(Boolean, default=False)
    previous_hash = Column(String(64))
    
    # Error tracking
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
