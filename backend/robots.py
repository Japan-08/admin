"""
Robots.txt and sitemap.xml handling for the RAGSuite Crawl subsystem.
"""
import requests
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlparse
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


async def check_robots_txt(base_url: str) -> bool:
    """
    Check if crawling is allowed by robots.txt.
    
    Args:
        base_url: Base URL to check
        
    Returns:
        True if crawling is allowed, False otherwise
    """
    try:
        parsed_url = urlparse(base_url)
        robots_url = f"{parsed_url.scheme}://{parsed_url.netloc}/robots.txt"
        
        response = requests.get(robots_url, timeout=10)
        if response.status_code != 200:
            # If robots.txt doesn't exist, assume crawling is allowed
            return True
        
        robots_content = response.text
        user_agents = ['*', 'RAGSuite-Crawler']
        
        for line in robots_content.split('\n'):
            line = line.strip()
            if line.startswith('User-agent:'):
                current_agent = line.split(':', 1)[1].strip()
                if current_agent in user_agents:
                    # Check subsequent Disallow/Allow directives
                    for next_line in robots_content.split('\n')[robots_content.split('\n').index(line) + 1:]:
                        next_line = next_line.strip()
                        if next_line.startswith('User-agent:'):
                            break
                        elif next_line.startswith('Disallow:'):
                            disallow_path = next_line.split(':', 1)[1].strip()
                            if disallow_path == '/' or base_url.endswith(disallow_path):
                                return False
                        elif next_line.startswith('Allow:'):
                            allow_path = next_line.split(':', 1)[1].strip()
                            if base_url.endswith(allow_path):
                                return True
        
        return True
        
    except Exception as e:
        logger.error(f"Error checking robots.txt for {base_url}: {e}")
        # If there's an error, assume crawling is allowed
        return True


async def get_sitemap_urls(base_url: str) -> List[str]:
    """
    Extract URLs from sitemap.xml.
    
    Args:
        base_url: Base URL to get sitemap for
        
    Returns:
        List of URLs from sitemap
    """
    try:
        parsed_url = urlparse(base_url)
        sitemap_url = f"{parsed_url.scheme}://{parsed_url.netloc}/sitemap.xml"
        
        response = requests.get(sitemap_url, timeout=10)
        if response.status_code != 200:
            return []
        
        urls = []
        root = ET.fromstring(response.content)
        
        # Handle sitemap index
        if root.tag.endswith('sitemapindex'):
            for sitemap in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap'):
                loc = sitemap.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                if loc is not None:
                    # Recursively get URLs from nested sitemap
                    nested_urls = await get_sitemap_urls(loc.text)
                    urls.extend(nested_urls)
        
        # Handle regular sitemap
        elif root.tag.endswith('urlset'):
            for url_elem in root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}url'):
                loc = url_elem.find('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                if loc is not None:
                    urls.append(loc.text)
        
        return urls[:100]  # Limit to 100 URLs
        
    except Exception as e:
        logger.error(f"Error getting sitemap URLs for {base_url}: {e}")
        return []


def parse_robots_txt(robots_content: str, user_agent: str = '*') -> dict:
    """
    Parse robots.txt content and return rules.
    
    Args:
        robots_content: Content of robots.txt file
        user_agent: User agent to check rules for
        
    Returns:
        Dictionary with 'allow' and 'disallow' rules
    """
    rules = {'allow': [], 'disallow': []}
    current_agent = None
    
    for line in robots_content.split('\n'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        
        if line.startswith('User-agent:'):
            current_agent = line.split(':', 1)[1].strip()
        elif line.startswith('Disallow:') and (current_agent == user_agent or current_agent == '*'):
            disallow_path = line.split(':', 1)[1].strip()
            rules['disallow'].append(disallow_path)
        elif line.startswith('Allow:') and (current_agent == user_agent or current_agent == '*'):
            allow_path = line.split(':', 1)[1].strip()
            rules['allow'].append(allow_path)
    
    return rules


def is_url_allowed(url: str, robots_rules: dict) -> bool:
    """
    Check if a URL is allowed by robots.txt rules.
    
    Args:
        url: URL to check
        robots_rules: Parsed robots.txt rules
        
    Returns:
        True if URL is allowed
    """
    from urllib.parse import urlparse
    
    parsed_url = urlparse(url)
    path = parsed_url.path
    
    # Check disallow rules first
    for disallow_path in robots_rules['disallow']:
        if disallow_path == '/':
            return False
        elif path.startswith(disallow_path):
            return False
    
    # Check allow rules
    for allow_path in robots_rules['allow']:
        if path.startswith(allow_path):
            return True
    
    return True
