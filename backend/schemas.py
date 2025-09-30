"""
Pydantic schemas for request/response models in the RAGSuite Crawl subsystem.
"""
from pydantic import BaseModel, HttpUrl, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class CrawlCadence(str, Enum):
    """Crawl frequency options."""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"


class CrawlHeadlessMode(str, Enum):
    """Headless browser mode options."""
    ON = "on"
    OFF = "off"
    AUTO = "auto"


class CrawlJobStatus(str, Enum):
    """Crawl job status options."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


# Request Schemas
class CrawlTargetCreate(BaseModel):
    """Schema for creating a new crawl target."""
    name: str = Field(..., min_length=1, max_length=255, description="Human-readable name for the crawl target")
    base_url: HttpUrl = Field(..., description="Base URL to start crawling from")
    depth: int = Field(1, ge=1, le=5, description="Maximum crawl depth (1-5)")
    cadence: CrawlCadence = Field(CrawlCadence.DAILY, description="How often to crawl")
    respect_robots: bool = Field(True, description="Whether to respect robots.txt")
    use_sitemap: bool = Field(True, description="Whether to use sitemap.xml for discovery")
    headless_mode: CrawlHeadlessMode = Field(CrawlHeadlessMode.AUTO, description="Headless browser mode")
    allowlist_patterns: List[str] = Field(default_factory=list, description="Regex patterns to allow")
    denylist_patterns: List[str] = Field(default_factory=list, description="Regex patterns to deny")
    content_types: List[str] = Field(default_factory=list, description="Allowed MIME types")
    language_detection: bool = Field(True, description="Enable language detection")
    dedup_enabled: bool = Field(True, description="Enable deduplication")
    user_agent: str = Field("RAGSuite-Crawler/1.0", max_length=500, description="User agent string")
    timeout_seconds: int = Field(30, ge=5, le=300, description="Request timeout in seconds")
    max_pages: int = Field(1000, ge=1, le=10000, description="Maximum pages to crawl")


class CrawlTargetUpdate(BaseModel):
    """Schema for updating an existing crawl target."""
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    base_url: Optional[HttpUrl] = None
    depth: Optional[int] = Field(None, ge=1, le=5)
    cadence: Optional[CrawlCadence] = None
    respect_robots: Optional[bool] = None
    use_sitemap: Optional[bool] = None
    headless_mode: Optional[CrawlHeadlessMode] = None
    allowlist_patterns: Optional[List[str]] = None
    denylist_patterns: Optional[List[str]] = None
    content_types: Optional[List[str]] = None
    language_detection: Optional[bool] = None
    dedup_enabled: Optional[bool] = None
    user_agent: Optional[str] = Field(None, max_length=500)
    timeout_seconds: Optional[int] = Field(None, ge=5, le=300)
    max_pages: Optional[int] = Field(None, ge=1, le=10000)
    is_active: Optional[bool] = None


class CrawlPreviewRequest(BaseModel):
    """Schema for crawl preview request."""
    url: HttpUrl = Field(..., description="URL to preview")
    headless_mode: CrawlHeadlessMode = Field(CrawlHeadlessMode.AUTO, description="Headless mode for preview")
    timeout_seconds: int = Field(3, ge=1, le=10, description="Preview timeout in seconds")


# Response Schemas
class CrawlTargetResponse(BaseModel):
    """Schema for crawl target response."""
    id: int
    name: str
    base_url: str
    depth: int
    cadence: CrawlCadence
    respect_robots: bool
    use_sitemap: bool
    headless_mode: CrawlHeadlessMode
    allowlist_patterns: List[str]
    denylist_patterns: List[str]
    content_types: List[str]
    language_detection: bool
    dedup_enabled: bool
    user_agent: str
    timeout_seconds: int
    max_pages: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class CrawlJobResponse(BaseModel):
    """Schema for crawl job response."""
    id: int
    target_id: int
    status: CrawlJobStatus
    pages_fetched: int
    pages_processed: int
    pages_failed: int
    errors_count: int
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime
    last_error: Optional[str]
    pages_per_minute: int
    total_duration_seconds: int
    is_incremental: bool
    previous_job_id: Optional[int]

    class Config:
        from_attributes = True


class CrawlJobStatusResponse(BaseModel):
    """Schema for detailed crawl job status."""
    job_id: int
    target_id: int
    target_name: str
    status: CrawlJobStatus
    progress: Dict[str, Any]  # pages_fetched, pages_processed, etc.
    timing: Dict[str, Any]  # started_at, finished_at, duration
    errors: List[str]
    performance: Dict[str, Any]  # pages_per_minute, etc.


class CrawlPreviewResponse(BaseModel):
    """Schema for crawl preview response."""
    url: str
    title: Optional[str]
    text_sample: str
    language: Optional[str]
    content_type: Optional[str]
    status_code: Optional[int]
    fetch_time_ms: int
    headless_used: bool
    error_message: Optional[str]


class CrawlPageResponse(BaseModel):
    """Schema for individual page crawl result."""
    id: int
    job_id: int
    url: str
    title: Optional[str]
    content: str
    content_hash: str
    status_code: Optional[int]
    content_type: Optional[str]
    content_length: Optional[int]
    language: Optional[str]
    fetch_time: datetime
    processing_time_ms: Optional[int]
    internal_links: List[str]
    external_links: List[str]
    is_new: bool
    is_updated: bool
    error_message: Optional[str]

    class Config:
        from_attributes = True


# Error Schemas
class ErrorResponse(BaseModel):
    """Schema for error responses."""
    error: str
    detail: Optional[str] = None
    status_code: int


class ValidationErrorResponse(BaseModel):
    """Schema for validation error responses."""
    error: str = "Validation Error"
    detail: List[Dict[str, Any]]
    status_code: int = 422


# List Response Schemas
class CrawlTargetListResponse(BaseModel):
    """Schema for paginated crawl targets list."""
    targets: List[CrawlTargetResponse]
    total: int
    page: int
    per_page: int


class CrawlJobListResponse(BaseModel):
    """Schema for paginated crawl jobs list."""
    jobs: List[CrawlJobResponse]
    total: int
    page: int
    per_page: int


class CrawlPageListResponse(BaseModel):
    """Schema for paginated crawl pages list."""
    pages: List[CrawlPageResponse]
    total: int
    page: int
    per_page: int
