"""
Scrapy-based crawler with Playwright integration for the RAGSuite Crawl subsystem.
"""
import asyncio
import logging
from typing import List, Dict, Any, Optional
from urllib.parse import urljoin, urlparse
import re
from datetime import datetime

from scrapy import Spider, Request
from scrapy.http import Response
from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings
from playwright.async_api import async_playwright, Browser, Page
import requests
from bs4 import BeautifulSoup
import hashlib

from ..models import CrawlTarget, CrawlJob
from ..robots import check_robots_txt, get_sitemap_urls
from ..filters import apply_filters, calculate_content_hash

logger = logging.getLogger(__name__)


class CrawlSpider(Spider):
    """
    Scrapy spider for crawling web pages with Playwright integration.
    """
    name = 'ragsuite_crawler'
    
    def __init__(self, target: CrawlTarget, job: CrawlJob):
        self.target = target
        self.job = job
        self.results = []
        self.visited_urls = set()
        self.playwright_browser = None
        self.playwright_page = None
        
    async def crawl(self) -> List[Dict[str, Any]]:
        """
        Main crawl method that orchestrates the crawling process.
        
        Returns:
            List of crawl results
        """
        try:
            # Initialize Playwright if needed
            if self.target.headless_mode in ['on', 'auto']:
                await self._init_playwright()
            
            # Check robots.txt if enabled
            if self.target.respect_robots:
                if not await check_robots_txt(self.target.base_url):
                    logger.warning(f"Robots.txt disallows crawling {self.target.base_url}")
                    return []
            
            # Get sitemap URLs if enabled
            start_urls = [self.target.base_url]
            if self.target.use_sitemap:
                sitemap_urls = await get_sitemap_urls(self.target.base_url)
                start_urls.extend(sitemap_urls[:50])  # Limit to 50 URLs from sitemap
            
            # Start crawling
            await self._crawl_urls(start_urls, self.target.depth)
            
            return self.results
            
        except Exception as e:
            logger.error(f"Crawl failed: {e}")
            raise
        finally:
            # Cleanup Playwright
            if self.playwright_browser:
                await self.playwright_browser.close()
    
    async def _init_playwright(self):
        """Initialize Playwright browser."""
        try:
            self.playwright = await async_playwright().start()
            self.playwright_browser = await self.playwright.chromium.launch(
                headless=True,
                args=['--no-sandbox', '--disable-dev-shm-usage']
            )
            self.playwright_page = await self.playwright_browser.new_page()
            await self.playwright_page.set_extra_http_headers({
                'User-Agent': self.target.user_agent
            })
        except Exception as e:
            logger.error(f"Failed to initialize Playwright: {e}")
            raise
    
    async def _crawl_urls(self, urls: List[str], max_depth: int):
        """
        Crawl URLs with depth control.
        
        Args:
            urls: List of URLs to crawl
            max_depth: Maximum crawl depth
        """
        current_depth = 0
        urls_to_crawl = {0: urls}
        
        while current_depth <= max_depth and urls_to_crawl.get(current_depth):
            depth_urls = urls_to_crawl[current_depth]
            next_urls = []
            
            logger.info(f"Crawling depth {current_depth} with {len(depth_urls)} URLs")
            
            for url in depth_urls:
                if url in self.visited_urls:
                    continue
                
                self.visited_urls.add(url)
                
                try:
                    # Apply URL filters
                    if not self._should_crawl_url(url):
                        continue
                    
                    # Crawl the URL
                    result = await self._crawl_single_url(url)
                    if result:
                        self.results.append(result)
                        
                        # Extract links for next depth
                        if current_depth < max_depth:
                            links = result.get('internal_links', [])
                            for link in links:
                                if link not in self.visited_urls:
                                    next_urls.append(link)
                
                except Exception as e:
                    logger.error(f"Error crawling {url}: {e}")
                    continue
            
            urls_to_crawl[current_depth + 1] = next_urls
            current_depth += 1
    
    async def _crawl_single_url(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Crawl a single URL.
        
        Args:
            url: URL to crawl
            
        Returns:
            Crawl result dictionary or None if failed
        """
        try:
            # Try regular HTTP request first
            response = await self._fetch_url(url)
            if not response:
                return None
            
            # Extract content
            content = self._extract_content(response)
            if not content:
                # Try Playwright if content is too short and auto mode is enabled
                if (self.target.headless_mode == 'auto' and 
                    len(content) < 100 and 
                    self.playwright_page):
                    content = await self._fetch_with_playwright(url)
            
            # Extract metadata
            title = self._extract_title(response)
            links = self._extract_links(response, url)
            
            # Detect language
            language = self._detect_language(content)
            
            return {
                'url': url,
                'title': title,
                'content': content,
                'status_code': response.status_code if hasattr(response, 'status_code') else 200,
                'content_type': response.headers.get('content-type', '') if hasattr(response, 'headers') else '',
                'language': language,
                'internal_links': links.get('internal', []),
                'external_links': links.get('external', []),
                'crawl_time': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error crawling {url}: {e}")
            return None
    
    async def _fetch_url(self, url: str) -> Optional[Any]:
        """
        Fetch URL using requests.
        
        Args:
            url: URL to fetch
            
        Returns:
            Response object or None
        """
        try:
            response = requests.get(
                url,
                headers={'User-Agent': self.target.user_agent},
                timeout=self.target.timeout_seconds,
                allow_redirects=True
            )
            return response
        except Exception as e:
            logger.error(f"Failed to fetch {url}: {e}")
            return None
    
    async def _fetch_with_playwright(self, url: str) -> str:
        """
        Fetch URL using Playwright for JavaScript-heavy pages.
        
        Args:
            url: URL to fetch
            
        Returns:
            Page content as string
        """
        try:
            await self.playwright_page.goto(url, timeout=3000)
            await self.playwright_page.wait_for_load_state('networkidle', timeout=3000)
            
            # Extract text content
            content = await self.playwright_page.evaluate("""
                () => {
                    // Remove script and style elements
                    const scripts = document.querySelectorAll('script, style');
                    scripts.forEach(el => el.remove());
                    
                    // Get main content
                    const main = document.querySelector('main, article, .content, #content');
                    if (main) {
                        return main.innerText;
                    }
                    
                    // Fallback to body
                    return document.body.innerText;
                }
            """)
            
            return content or ""
            
        except Exception as e:
            logger.error(f"Playwright fetch failed for {url}: {e}")
            return ""
    
    def _extract_content(self, response: Any) -> str:
        """
        Extract text content from response.
        
        Args:
            response: HTTP response object
            
        Returns:
            Extracted text content
        """
        try:
            if hasattr(response, 'text'):
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # Remove script and style elements
                for script in soup(["script", "style"]):
                    script.decompose()
                
                # Get text
                text = soup.get_text()
                
                # Clean up whitespace
                lines = (line.strip() for line in text.splitlines())
                chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                text = ' '.join(chunk for chunk in chunks if chunk)
                
                return text
            return ""
        except Exception as e:
            logger.error(f"Content extraction failed: {e}")
            return ""
    
    def _extract_title(self, response: Any) -> str:
        """
        Extract page title from response.
        
        Args:
            response: HTTP response object
            
        Returns:
            Page title
        """
        try:
            if hasattr(response, 'text'):
                soup = BeautifulSoup(response.text, 'html.parser')
                title_tag = soup.find('title')
                return title_tag.get_text().strip() if title_tag else ""
            return ""
        except Exception as e:
            logger.error(f"Title extraction failed: {e}")
            return ""
    
    def _extract_links(self, response: Any, base_url: str) -> Dict[str, List[str]]:
        """
        Extract internal and external links from response.
        
        Args:
            response: HTTP response object
            base_url: Base URL for determining internal links
            
        Returns:
            Dictionary with 'internal' and 'external' link lists
        """
        try:
            if not hasattr(response, 'text'):
                return {'internal': [], 'external': []}
            
            soup = BeautifulSoup(response.text, 'html.parser')
            links = soup.find_all('a', href=True)
            
            internal_links = []
            external_links = []
            base_domain = urlparse(base_url).netloc
            
            for link in links:
                href = link['href']
                full_url = urljoin(base_url, href)
                link_domain = urlparse(full_url).netloc
                
                if link_domain == base_domain:
                    internal_links.append(full_url)
                else:
                    external_links.append(full_url)
            
            return {
                'internal': internal_links,
                'external': external_links
            }
            
        except Exception as e:
            logger.error(f"Link extraction failed: {e}")
            return {'internal': [], 'external': []}
    
    def _detect_language(self, content: str) -> str:
        """
        Simple language detection based on content.
        
        Args:
            content: Text content to analyze
            
        Returns:
            Detected language code
        """
        # Simple heuristic-based language detection
        # This is a basic implementation - in production, use a proper language detection library
        
        if not content:
            return "unknown"
        
        # Check for common English words
        english_words = ['the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by']
        english_count = sum(1 for word in english_words if word in content.lower())
        
        if english_count > 5:
            return "en"
        
        # Check for common Spanish words
        spanish_words = ['el', 'la', 'de', 'que', 'y', 'a', 'en', 'un', 'es', 'se', 'no', 'te', 'lo', 'le', 'da']
        spanish_count = sum(1 for word in spanish_words if word in content.lower())
        
        if spanish_count > 5:
            return "es"
        
        return "unknown"
    
    def _should_crawl_url(self, url: str) -> bool:
        """
        Check if URL should be crawled based on filters.
        
        Args:
            url: URL to check
            
        Returns:
            True if URL should be crawled
        """
        try:
            # Check allowlist patterns
            if self.target.allowlist_patterns:
                if not any(re.search(pattern, url) for pattern in self.target.allowlist_patterns):
                    return False
            
            # Check denylist patterns
            if self.target.denylist_patterns:
                if any(re.search(pattern, url) for pattern in self.target.denylist_patterns):
                    return False
            
            # Check file extensions
            path = urlparse(url).path.lower()
            ignored_extensions = ['.pdf', '.jpg', '.jpeg', '.png', '.gif', '.svg', '.mp4', '.mp3', '.zip']
            if any(path.endswith(ext) for ext in ignored_extensions):
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"URL filter check failed for {url}: {e}")
            return False
