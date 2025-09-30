"""
Playwright-based preview functionality for the RAGSuite Crawl subsystem.
"""
import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import time

from playwright.async_api import async_playwright, Browser, Page
from bs4 import BeautifulSoup
import requests

logger = logging.getLogger(__name__)


async def run_preview(url: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run a preview of a URL using Playwright.
    
    Args:
        url: URL to preview
        config: Preview configuration
        
    Returns:
        Preview result dictionary
    """
    start_time = time.time()
    browser = None
    
    try:
        logger.info(f"Starting preview for URL: {url}")
        
        # Initialize Playwright
        playwright = await async_playwright().start()
        browser = await playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )
        
        page = await browser.new_page()
        
        # Set user agent
        user_agent = config.get('user_agent', 'RAGSuite-Crawler/1.0')
        await page.set_extra_http_headers({'User-Agent': user_agent})
        
        # Navigate to URL
        timeout_ms = config.get('timeout_seconds', 3) * 1000
        await page.goto(url, timeout=timeout_ms)
        
        # Wait for page to load
        await page.wait_for_load_state('networkidle', timeout=timeout_ms)
        
        # Extract content
        title = await page.title()
        content = await extract_page_content(page)
        language = await detect_language(page)
        content_type = await get_content_type(page)
        
        # Get status code
        status_code = await get_status_code(page)
        
        fetch_time = int((time.time() - start_time) * 1000)
        
        result = {
            'url': url,
            'title': title,
            'text_sample': content[:1000],  # First 1000 characters
            'language': language,
            'content_type': content_type,
            'status_code': status_code,
            'fetch_time_ms': fetch_time,
            'headless_used': True,
            'success': True
        }
        
        logger.info(f"Preview completed for {url} in {fetch_time}ms")
        return result
        
    except Exception as e:
        logger.error(f"Preview failed for {url}: {e}")
        return {
            'url': url,
            'title': None,
            'text_sample': '',
            'language': None,
            'content_type': None,
            'status_code': None,
            'fetch_time_ms': int((time.time() - start_time) * 1000),
            'headless_used': True,
            'success': False,
            'error_message': str(e)
        }
    finally:
        if browser:
            await browser.close()


async def extract_page_content(page: Page) -> str:
    """
    Extract text content from a Playwright page.
    
    Args:
        page: Playwright page object
        
    Returns:
        Extracted text content
    """
    try:
        # Try to get main content first
        content = await page.evaluate("""
            () => {
                // Remove script and style elements
                const scripts = document.querySelectorAll('script, style, nav, header, footer');
                scripts.forEach(el => el.remove());
                
                // Try to find main content areas
                const mainSelectors = [
                    'main', 'article', '.content', '#content', 
                    '.main-content', '.post-content', '.entry-content'
                ];
                
                for (const selector of mainSelectors) {
                    const element = document.querySelector(selector);
                    if (element && element.innerText.trim().length > 100) {
                        return element.innerText;
                    }
                }
                
                // Fallback to body
                return document.body.innerText;
            }
        """)
        
        # Clean up the content
        if content:
            # Remove extra whitespace
            lines = [line.strip() for line in content.split('\n') if line.strip()]
            content = '\n'.join(lines)
            
            # Limit length
            if len(content) > 5000:
                content = content[:5000] + '...'
        
        return content or ""
        
    except Exception as e:
        logger.error(f"Content extraction failed: {e}")
        return ""


async def detect_language(page: Page) -> Optional[str]:
    """
    Detect page language.
    
    Args:
        page: Playwright page object
        
    Returns:
        Detected language code or None
    """
    try:
        # Check HTML lang attribute
        lang = await page.get_attribute('html', 'lang')
        if lang:
            return lang.split('-')[0]  # Return primary language code
        
        # Check meta tags
        meta_lang = await page.evaluate("""
            () => {
                const meta = document.querySelector('meta[http-equiv="content-language"]');
                return meta ? meta.getAttribute('content') : null;
            }
        """)
        
        if meta_lang:
            return meta_lang.split('-')[0]
        
        # Simple content-based detection
        content = await page.evaluate("() => document.body.innerText")
        if content:
            # Basic heuristic detection
            english_words = ['the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by']
            english_count = sum(1 for word in english_words if word in content.lower())
            
            if english_count > 10:
                return 'en'
        
        return None
        
    except Exception as e:
        logger.error(f"Language detection failed: {e}")
        return None


async def get_content_type(page: Page) -> Optional[str]:
    """
    Get page content type.
    
    Args:
        page: Playwright page object
        
    Returns:
        Content type string or None
    """
    try:
        response = await page.goto(page.url, wait_until='domcontentloaded')
        if response:
            return response.headers.get('content-type', '')
        return None
    except Exception as e:
        logger.error(f"Content type detection failed: {e}")
        return None


async def get_status_code(page: Page) -> Optional[int]:
    """
    Get page status code.
    
    Args:
        page: Playwright page object
        
    Returns:
        Status code or None
    """
    try:
        response = await page.goto(page.url, wait_until='domcontentloaded')
        if response:
            return response.status
        return None
    except Exception as e:
        logger.error(f"Status code detection failed: {e}")
        return None


async def run_preview_fallback(url: str, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Fallback preview using requests when Playwright fails.
    
    Args:
        url: URL to preview
        config: Preview configuration
        
    Returns:
        Preview result dictionary
    """
    start_time = time.time()
    
    try:
        logger.info(f"Running fallback preview for URL: {url}")
        
        response = requests.get(
            url,
            headers={'User-Agent': config.get('user_agent', 'RAGSuite-Crawler/1.0')},
            timeout=config.get('timeout_seconds', 3)
        )
        
        # Parse HTML
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style"]):
            script.decompose()
        
        # Get title
        title = soup.find('title')
        title_text = title.get_text().strip() if title else ""
        
        # Get content
        content = soup.get_text()
        lines = (line.strip() for line in content.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        content = ' '.join(chunk for chunk in chunks if chunk)
        
        fetch_time = int((time.time() - start_time) * 1000)
        
        return {
            'url': url,
            'title': title_text,
            'text_sample': content[:1000],
            'language': None,
            'content_type': response.headers.get('content-type', ''),
            'status_code': response.status_code,
            'fetch_time_ms': fetch_time,
            'headless_used': False,
            'success': True
        }
        
    except Exception as e:
        logger.error(f"Fallback preview failed for {url}: {e}")
        return {
            'url': url,
            'title': None,
            'text_sample': '',
            'language': None,
            'content_type': None,
            'status_code': None,
            'fetch_time_ms': int((time.time() - start_time) * 1000),
            'headless_used': False,
            'success': False,
            'error_message': str(e)
        }
