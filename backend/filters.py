"""
Content filtering and deduplication for the RAGSuite Crawl subsystem.
"""
import re
import hashlib
from typing import Dict, Any, List, Optional
from urllib.parse import urlparse
import logging

logger = logging.getLogger(__name__)


def apply_filters(result: Dict[str, Any], target) -> bool:
    """
    Apply all filters to a crawl result.
    
    Args:
        result: Crawl result dictionary
        target: Crawl target configuration
        
    Returns:
        True if result passes all filters
    """
    try:
        url = result.get('url', '')
        content = result.get('content', '')
        content_type = result.get('content_type', '')
        
        # Check URL patterns
        if not _check_url_patterns(url, target):
            return False
        
        # Check content type
        if not _check_content_type(content_type, target):
            return False
        
        # Check content quality
        if not _check_content_quality(content):
            return False
        
        # Check language if enabled
        if target.language_detection:
            if not _check_language(result.get('language'), target):
                return False
        
        return True
        
    except Exception as e:
        logger.error(f"Filter application failed: {e}")
        return False


def _check_url_patterns(url: str, target) -> bool:
    """
    Check URL against allowlist and denylist patterns.
    
    Args:
        url: URL to check
        target: Crawl target configuration
        
    Returns:
        True if URL passes pattern checks
    """
    try:
        # Check allowlist patterns
        if target.allowlist_patterns:
            if not any(re.search(pattern, url) for pattern in target.allowlist_patterns):
                return False
        
        # Check denylist patterns
        if target.denylist_patterns:
            if any(re.search(pattern, url) for pattern in target.denylist_patterns):
                return False
        
        # Check file extensions
        path = urlparse(url).path.lower()
        ignored_extensions = ['.pdf', '.jpg', '.jpeg', '.png', '.gif', '.svg', '.mp4', '.mp3', '.zip', '.doc', '.docx']
        if any(path.endswith(ext) for ext in ignored_extensions):
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"URL pattern check failed for {url}: {e}")
        return True  # Allow on error


def _check_content_type(content_type: str, target) -> bool:
    """
    Check content type against allowed types.
    
    Args:
        content_type: MIME content type
        target: Crawl target configuration
        
    Returns:
        True if content type is allowed
    """
    try:
        if not target.content_types:
            return True
        
        if not content_type:
            return True
        
        # Extract main content type
        main_type = content_type.split(';')[0].strip().lower()
        
        # Check against allowed types
        for allowed_type in target.content_types:
            if allowed_type.lower() in main_type or main_type in allowed_type.lower():
                return True
        
        return False
        
    except Exception as e:
        logger.error(f"Content type check failed: {e}")
        return True  # Allow on error


def _check_content_quality(content: str) -> bool:
    """
    Check content quality and length.
    
    Args:
        content: Text content to check
        
    Returns:
        True if content meets quality standards
    """
    try:
        if not content:
            return False
        
        # Check minimum length
        if len(content.strip()) < 50:
            return False
        
        # Check for too much whitespace
        if len(content.strip()) / len(content) < 0.5:
            return False
        
        # Check for common low-quality indicators
        low_quality_indicators = [
            '404', 'not found', 'error', 'page not found',
            'under construction', 'coming soon', 'maintenance'
        ]
        
        content_lower = content.lower()
        if any(indicator in content_lower for indicator in low_quality_indicators):
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"Content quality check failed: {e}")
        return True  # Allow on error


def _check_language(language: Optional[str], target) -> bool:
    """
    Check if content language is acceptable.
    
    Args:
        language: Detected language code
        target: Crawl target configuration
        
    Returns:
        True if language is acceptable
    """
    try:
        # For now, accept all languages
        # In the future, this could be configured per target
        return True
        
    except Exception as e:
        logger.error(f"Language check failed: {e}")
        return True  # Allow on error


def calculate_content_hash(content: str) -> str:
    """
    Calculate content hash for deduplication.
    
    Args:
        content: Text content to hash
        
    Returns:
        SHA-256 hash of content
    """
    try:
        # Normalize content before hashing
        normalized_content = _normalize_content(content)
        
        # Calculate hash
        hash_obj = hashlib.sha256()
        hash_obj.update(normalized_content.encode('utf-8'))
        return hash_obj.hexdigest()
        
    except Exception as e:
        logger.error(f"Content hash calculation failed: {e}")
        return ""


def _normalize_content(content: str) -> str:
    """
    Normalize content for consistent hashing.
    
    Args:
        content: Text content to normalize
        
    Returns:
        Normalized content string
    """
    try:
        # Convert to lowercase
        normalized = content.lower()
        
        # Remove extra whitespace
        normalized = re.sub(r'\s+', ' ', normalized)
        
        # Remove common punctuation variations
        normalized = re.sub(r'[""''`]', '"', normalized)
        normalized = re.sub(r'[–—]', '-', normalized)
        
        # Remove extra spaces around punctuation
        normalized = re.sub(r'\s+([.,!?;:])', r'\1', normalized)
        
        return normalized.strip()
        
    except Exception as e:
        logger.error(f"Content normalization failed: {e}")
        return content


def is_duplicate_content(content: str, existing_hashes: List[str]) -> bool:
    """
    Check if content is a duplicate based on existing hashes.
    
    Args:
        content: Content to check
        existing_hashes: List of existing content hashes
        
    Returns:
        True if content is a duplicate
    """
    try:
        content_hash = calculate_content_hash(content)
        return content_hash in existing_hashes
        
    except Exception as e:
        logger.error(f"Duplicate check failed: {e}")
        return False


def extract_keywords(content: str, max_keywords: int = 10) -> List[str]:
    """
    Extract keywords from content for indexing.
    
    Args:
        content: Text content to extract keywords from
        max_keywords: Maximum number of keywords to return
        
    Returns:
        List of extracted keywords
    """
    try:
        # Simple keyword extraction
        # Remove common stop words
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by',
            'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did',
            'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those'
        }
        
        # Extract words
        words = re.findall(r'\b[a-zA-Z]{3,}\b', content.lower())
        
        # Filter out stop words and count frequency
        word_counts = {}
        for word in words:
            if word not in stop_words:
                word_counts[word] = word_counts.get(word, 0) + 1
        
        # Sort by frequency and return top keywords
        sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
        return [word for word, count in sorted_words[:max_keywords]]
        
    except Exception as e:
        logger.error(f"Keyword extraction failed: {e}")
        return []


def clean_content(content: str) -> str:
    """
    Clean and normalize content for storage.
    
    Args:
        content: Raw content to clean
        
    Returns:
        Cleaned content string
    """
    try:
        # Remove extra whitespace
        content = re.sub(r'\s+', ' ', content)
        
        # Remove common HTML entities
        html_entities = {
            '&amp;': '&',
            '&lt;': '<',
            '&gt;': '>',
            '&quot;': '"',
            '&apos;': "'",
            '&nbsp;': ' '
        }
        
        for entity, replacement in html_entities.items():
            content = content.replace(entity, replacement)
        
        # Remove extra spaces
        content = re.sub(r' +', ' ', content)
        
        return content.strip()
        
    except Exception as e:
        logger.error(f"Content cleaning failed: {e}")
        return content
