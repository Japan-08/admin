"""
Model tests for the RAGSuite Crawl subsystem.
"""
import pytest
from datetime import datetime
from sqlalchemy.orm import Session

from ..models import CrawlTarget, CrawlJob, CrawlPage, CrawlCadence, CrawlHeadlessMode, CrawlJobStatus


class TestCrawlTargetModel:
    """Test CrawlTarget model."""
    
    def test_create_crawl_target(self, db_session: Session):
        """Test creating a crawl target."""
        target = CrawlTarget(
            name="Test Target",
            base_url="https://example.com",
            depth=2,
            cadence=CrawlCadence.DAILY,
            respect_robots=True,
            use_sitemap=True,
            headless_mode=CrawlHeadlessMode.AUTO,
            allowlist_patterns=[".*example\\.com.*"],
            denylist_patterns=[".*admin.*"],
            content_types=["text/html"],
            language_detection=True,
            dedup_enabled=True,
            user_agent="Test-Crawler/1.0",
            timeout_seconds=30,
            max_pages=100
        )
        
        db_session.add(target)
        db_session.commit()
        db_session.refresh(target)
        
        assert target.id is not None
        assert target.name == "Test Target"
        assert target.base_url == "https://example.com"
        assert target.depth == 2
        assert target.cadence == CrawlCadence.DAILY
        assert target.respect_robots is True
        assert target.use_sitemap is True
        assert target.headless_mode == CrawlHeadlessMode.AUTO
        assert target.allowlist_patterns == [".*example\\.com.*"]
        assert target.denylist_patterns == [".*admin.*"]
        assert target.content_types == ["text/html"]
        assert target.language_detection is True
        assert target.dedup_enabled is True
        assert target.user_agent == "Test-Crawler/1.0"
        assert target.timeout_seconds == 30
        assert target.max_pages == 100
        assert target.is_active is True
        assert target.created_at is not None
    
    def test_crawl_target_defaults(self, db_session: Session):
        """Test crawl target default values."""
        target = CrawlTarget(
            name="Default Target",
            base_url="https://example.com"
        )
        
        db_session.add(target)
        db_session.commit()
        db_session.refresh(target)
        
        assert target.depth == 1
        assert target.cadence == CrawlCadence.DAILY
        assert target.respect_robots is True
        assert target.use_sitemap is True
        assert target.headless_mode == CrawlHeadlessMode.AUTO
        assert target.allowlist_patterns == []
        assert target.denylist_patterns == []
        assert target.content_types == []
        assert target.language_detection is True
        assert target.dedup_enabled is True
        assert target.user_agent == "RAGSuite-Crawler/1.0"
        assert target.timeout_seconds == 30
        assert target.max_pages == 1000
        assert target.is_active is True


class TestCrawlJobModel:
    """Test CrawlJob model."""
    
    def test_create_crawl_job(self, db_session: Session, sample_target):
        """Test creating a crawl job."""
        job = CrawlJob(
            target_id=sample_target.id,
            status=CrawlJobStatus.PENDING,
            job_config={"test": "config"},
            is_incremental=False
        )
        
        db_session.add(job)
        db_session.commit()
        db_session.refresh(job)
        
        assert job.id is not None
        assert job.target_id == sample_target.id
        assert job.status == CrawlJobStatus.PENDING
        assert job.pages_fetched == 0
        assert job.pages_processed == 0
        assert job.pages_failed == 0
        assert job.errors_count == 0
        assert job.job_config == {"test": "config"}
        assert job.is_incremental is False
        assert job.created_at is not None
    
    def test_crawl_job_defaults(self, db_session: Session, sample_target):
        """Test crawl job default values."""
        job = CrawlJob(target_id=sample_target.id)
        
        db_session.add(job)
        db_session.commit()
        db_session.refresh(job)
        
        assert job.status == CrawlJobStatus.PENDING
        assert job.pages_fetched == 0
        assert job.pages_processed == 0
        assert job.pages_failed == 0
        assert job.errors_count == 0
        assert job.pages_per_minute == 0
        assert job.total_duration_seconds == 0
        assert job.is_incremental is False
        assert job.created_at is not None


class TestCrawlPageModel:
    """Test CrawlPage model."""
    
    def test_create_crawl_page(self, db_session: Session, sample_job):
        """Test creating a crawl page."""
        page = CrawlPage(
            job_id=sample_job.id,
            url="https://example.com/page1",
            title="Test Page",
            content="This is test content",
            content_hash="test_hash_123",
            status_code=200,
            content_type="text/html",
            content_length=20,
            language="en",
            internal_links=["https://example.com/page2"],
            external_links=["https://external.com"],
            is_new=True,
            is_updated=False,
            processing_time_ms=1500
        )
        
        db_session.add(page)
        db_session.commit()
        db_session.refresh(page)
        
        assert page.id is not None
        assert page.job_id == sample_job.id
        assert page.url == "https://example.com/page1"
        assert page.title == "Test Page"
        assert page.content == "This is test content"
        assert page.content_hash == "test_hash_123"
        assert page.status_code == 200
        assert page.content_type == "text/html"
        assert page.content_length == 20
        assert page.language == "en"
        assert page.internal_links == ["https://example.com/page2"]
        assert page.external_links == ["https://external.com"]
        assert page.is_new is True
        assert page.is_updated is False
        assert page.processing_time_ms == 1500
        assert page.fetch_time is not None
    
    def test_crawl_page_defaults(self, db_session: Session, sample_job):
        """Test crawl page default values."""
        page = CrawlPage(
            job_id=sample_job.id,
            url="https://example.com/page1",
            content="Test content"
        )
        
        db_session.add(page)
        db_session.commit()
        db_session.refresh(page)
        
        assert page.title is None
        assert page.content_hash is None
        assert page.status_code is None
        assert page.content_type is None
        assert page.content_length is None
        assert page.language is None
        assert page.internal_links == []
        assert page.external_links == []
        assert page.is_new is True
        assert page.is_updated is False
        assert page.previous_hash is None
        assert page.error_message is None
        assert page.retry_count == 0
        assert page.fetch_time is not None


class TestModelRelationships:
    """Test model relationships."""
    
    def test_crawl_job_target_relationship(self, db_session: Session, sample_target):
        """Test relationship between crawl job and target."""
        job = CrawlJob(target_id=sample_target.id)
        db_session.add(job)
        db_session.commit()
        db_session.refresh(job)
        
        # Test that we can access the target through the job
        assert job.target_id == sample_target.id
    
    def test_crawl_page_job_relationship(self, db_session: Session, sample_job):
        """Test relationship between crawl page and job."""
        page = CrawlPage(
            job_id=sample_job.id,
            url="https://example.com/page1",
            content="Test content"
        )
        db_session.add(page)
        db_session.commit()
        db_session.refresh(page)
        
        # Test that we can access the job through the page
        assert page.job_id == sample_job.id
