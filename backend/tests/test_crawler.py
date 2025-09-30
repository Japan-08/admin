"""
Crawler functionality tests for the RAGSuite Crawl subsystem.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from ..crawler.spider import CrawlSpider
from ..models import CrawlTarget, CrawlJob, CrawlCadence, CrawlHeadlessMode, CrawlJobStatus


class TestCrawlSpider:
    """Test CrawlSpider functionality."""
    
    @pytest.fixture
    def mock_target(self):
        """Create a mock crawl target."""
        target = Mock(spec=CrawlTarget)
        target.id = 1
        target.name = "Test Target"
        target.base_url = "https://example.com"
        target.depth = 2
        target.respect_robots = True
        target.use_sitemap = True
        target.headless_mode = CrawlHeadlessMode.AUTO
        target.allowlist_patterns = []
        target.denylist_patterns = []
        target.content_types = []
        target.language_detection = True
        target.dedup_enabled = True
        target.user_agent = "Test-Crawler/1.0"
        target.timeout_seconds = 30
        target.max_pages = 100
        return target
    
    @pytest.fixture
    def mock_job(self):
        """Create a mock crawl job."""
        job = Mock(spec=CrawlJob)
        job.id = 1
        job.target_id = 1
        job.status = CrawlJobStatus.PENDING
        return job
    
    @pytest.fixture
    def spider(self, mock_target, mock_job):
        """Create a CrawlSpider instance."""
        return CrawlSpider(mock_target, mock_job)
    
    def test_spider_initialization(self, spider, mock_target, mock_job):
        """Test spider initialization."""
        assert spider.target == mock_target
        assert spider.job == mock_job
        assert spider.name == 'ragsuite_crawler'
        assert spider.results == []
        assert spider.visited_urls == set()
        assert spider.playwright_browser is None
        assert spider.playwright_page is None
    
    def test_should_crawl_url_allowlist(self, spider):
        """Test URL filtering with allowlist patterns."""
        spider.target.allowlist_patterns = [".*example\\.com.*"]
        spider.target.denylist_patterns = []
        
        # Should crawl URLs matching allowlist
        assert spider._should_crawl_url("https://example.com/page1") is True
        assert spider._should_crawl_url("https://example.com/page2") is True
        
        # Should not crawl URLs not matching allowlist
        assert spider._should_crawl_url("https://other.com/page1") is False
    
    def test_should_crawl_url_denylist(self, spider):
        """Test URL filtering with denylist patterns."""
        spider.target.allowlist_patterns = []
        spider.target.denylist_patterns = [".*admin.*", ".*login.*"]
        
        # Should crawl URLs not matching denylist
        assert spider._should_crawl_url("https://example.com/page1") is True
        assert spider._should_crawl_url("https://example.com/about") is True
        
        # Should not crawl URLs matching denylist
        assert spider._should_crawl_url("https://example.com/admin") is False
        assert spider._should_crawl_url("https://example.com/login") is False
    
    def test_should_crawl_url_file_extensions(self, spider):
        """Test URL filtering for file extensions."""
        spider.target.allowlist_patterns = []
        spider.target.denylist_patterns = []
        
        # Should crawl HTML pages
        assert spider._should_crawl_url("https://example.com/page.html") is True
        assert spider._should_crawl_url("https://example.com/page") is True
        
        # Should not crawl file downloads
        assert spider._should_crawl_url("https://example.com/file.pdf") is False
        assert spider._should_crawl_url("https://example.com/image.jpg") is False
        assert spider._should_crawl_url("https://example.com/video.mp4") is False
    
    def test_extract_content(self, spider):
        """Test content extraction from response."""
        # Mock response with HTML content
        mock_response = Mock()
        mock_response.text = """
        <html>
            <head><title>Test Page</title></head>
            <body>
                <h1>Main Heading</h1>
                <p>This is a test paragraph with <strong>bold text</strong>.</p>
                <script>console.log('test');</script>
                <style>body { color: red; }</style>
            </body>
        </html>
        """
        
        content = spider._extract_content(mock_response)
        
        # Should extract text content
        assert "Main Heading" in content
        assert "This is a test paragraph with bold text" in content
        
        # Should remove script and style content
        assert "console.log" not in content
        assert "body { color: red; }" not in content
    
    def test_extract_title(self, spider):
        """Test title extraction from response."""
        # Mock response with HTML content
        mock_response = Mock()
        mock_response.text = """
        <html>
            <head><title>Test Page Title</title></head>
            <body>Content</body>
        </html>
        """
        
        title = spider._extract_title(mock_response)
        assert title == "Test Page Title"
    
    def test_extract_links(self, spider):
        """Test link extraction from response."""
        # Mock response with HTML content
        mock_response = Mock()
        mock_response.text = """
        <html>
            <body>
                <a href="/internal1">Internal Link 1</a>
                <a href="/internal2">Internal Link 2</a>
                <a href="https://external.com">External Link</a>
                <a href="https://example.com/absolute">Absolute Internal</a>
            </body>
        </html>
        """
        
        links = spider._extract_links(mock_response, "https://example.com")
        
        # Should extract internal and external links
        assert "internal" in links
        assert "external" in links
        
        # Should have internal links
        assert "https://example.com/internal1" in links["internal"]
        assert "https://example.com/internal2" in links["internal"]
        assert "https://example.com/absolute" in links["internal"]
        
        # Should have external links
        assert "https://external.com" in links["external"]
    
    def test_detect_language_english(self, spider):
        """Test language detection for English content."""
        english_content = """
        The quick brown fox jumps over the lazy dog. This is a test sentence.
        The cat sat on the mat. The dog ran in the park. The bird flew high.
        """
        
        language = spider._detect_language(english_content)
        assert language == "en"
    
    def test_detect_language_spanish(self, spider):
        """Test language detection for Spanish content."""
        spanish_content = """
        El gato se sentó en la alfombra. El perro corrió en el parque.
        La casa es grande y bonita. El libro está en la mesa.
        """
        
        language = spider._detect_language(spanish_content)
        assert language == "es"
    
    def test_detect_language_unknown(self, spider):
        """Test language detection for unknown content."""
        unknown_content = "1234567890 !@#$%^&*()"
        
        language = spider._detect_language(unknown_content)
        assert language == "unknown"
    
    @pytest.mark.asyncio
    async def test_crawl_single_url_success(self, spider):
        """Test successful single URL crawling."""
        # Mock the fetch and extraction methods
        spider._fetch_url = AsyncMock(return_value=Mock(
            status_code=200,
            headers={'content-type': 'text/html'},
            text="<html><head><title>Test</title></head><body>Content</body></html>"
        ))
        spider._extract_content = Mock(return_value="Test content")
        spider._extract_title = Mock(return_value="Test Title")
        spider._extract_links = Mock(return_value={"internal": [], "external": []})
        spider._detect_language = Mock(return_value="en")
        
        result = await spider._crawl_single_url("https://example.com")
        
        assert result is not None
        assert result["url"] == "https://example.com"
        assert result["title"] == "Test Title"
        assert result["content"] == "Test content"
        assert result["status_code"] == 200
        assert result["content_type"] == "text/html"
        assert result["language"] == "en"
    
    @pytest.mark.asyncio
    async def test_crawl_single_url_failure(self, spider):
        """Test failed single URL crawling."""
        # Mock the fetch method to return None (failure)
        spider._fetch_url = AsyncMock(return_value=None)
        
        result = await spider._crawl_single_url("https://example.com")
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_crawl_urls_depth_control(self, spider):
        """Test URL crawling with depth control."""
        # Mock the crawl_single_url method
        spider._crawl_single_url = AsyncMock(return_value={
            "url": "https://example.com",
            "title": "Test",
            "content": "Content",
            "internal_links": ["https://example.com/page1", "https://example.com/page2"]
        })
        
        urls = ["https://example.com"]
        max_depth = 2
        
        await spider._crawl_urls(urls, max_depth)
        
        # Should have called crawl_single_url for the initial URL
        assert spider._crawl_single_url.call_count >= 1
        
        # Should have added results
        assert len(spider.results) >= 1
