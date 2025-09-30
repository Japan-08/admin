from fastapi import FastAPI, HTTPException
from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig, CacheMode
from pydantic import BaseModel, HttpUrl
from typing import List, Dict, Optional
from urllib.parse import urlparse, urljoin
import asyncio
import re
from datetime import datetime
import json

app = FastAPI()


class CrawlRequest(BaseModel):
    """
    Defines the request body for the recursive crawl endpoint with new options.
    """
    urls: List[HttpUrl]
    max_depth: int = 1
    ignore_file_extensions: Optional[List[str]] = None
    exclusion_patterns: Optional[List[str]] = None
    user_agent: Optional[str] = None


class CrawlResponse(BaseModel):
    """
    Defines the response structure for each crawled page.
    """
    url: str
    status_code: int
    raw_content: Optional[str]
    content: Optional[str]
    metadata: dict
    internal_links_count: Optional[int]
    external_links_count: Optional[int]
    crawl_date: str


def is_internal_link(base_url: str, link: str) -> bool:
    """Checks if a given link is an internal link to the base domain."""
    base_domain = urlparse(base_url).netloc
    link_domain = urlparse(link).netloc
    return base_domain == link_domain and link_domain != None


def has_ignored_extension(url: str, ignored_extensions: List[str]) -> bool:
    """Checks if a URL has an extension that should be ignored."""
    if not ignored_extensions:
        return False
    path = urlparse(url).path
    extension = path.split('.')[-1].lower()
    return extension in [ext.strip('.') for ext in ignored_extensions]


def matches_exclusion_patterns(url: str, exclusion_patterns: List[str]) -> bool:
    """Checks if a URL matches any of the provided regex exclusion patterns."""
    if not exclusion_patterns:
        return False
    for pattern in exclusion_patterns:
        if re.search(pattern, url):
            return True
    return False


def process_result(result) -> CrawlResponse:
    """
    Process a single crawl result and return structured data with cleaned content.
    Args:
        result: CrawlResult object containing page data and metadata
    """
    raw_content = result.markdown.raw_markdown if result.markdown else None
    cleaned_content = raw_content if raw_content else ""
    cleaned_content = re.sub(r'#{1,6}\s*', '', cleaned_content)
    cleaned_content = re.sub(r'[\*_`\'">~]', '', cleaned_content)
    cleaned_content = re.sub(r'[\xa0\s",]+', ' ', cleaned_content)
    url_pattern = re.compile(r'https?://\S+|www\.\S+|\[.*?\]\(.*?\)')
    cleaned_content = url_pattern.sub('', cleaned_content)
    content = cleaned_content.strip()

    internal_links_count = len(result.links.get("internal", [])) if result.links else None
    external_links_count = len(result.links.get("external", [])) if result.links else None

    return CrawlResponse(
        url=result.url,
        status_code=result.status_code,
        raw_content=raw_content,
        content=content,
        metadata=result.metadata,
        internal_links_count=internal_links_count,
        external_links_count=external_links_count,
        crawl_date=datetime.now().isoformat()
    )


async def recursive_crawl(
        start_urls: List[str],
        max_depth: int,
        ignore_file_extensions: Optional[List[str]] = None,
        exclusion_patterns: Optional[List[str]] = None,
        user_agent: Optional[str] = None
) -> Dict[str, List]:
    """
    Performs a recursive crawl on a list of URLs up to a specified depth
    with advanced options, including error handling.
    """
    browser_config = BrowserConfig(headless=True, verbose=False, user_agent=user_agent)
    run_config = CrawlerRunConfig(
        cache_mode=CacheMode.BYPASS,
        check_robots_txt=True,
        stream=False,
        word_count_threshold=10,
        excluded_tags=['form', 'header', 'footer', 'img', 'nav', 'button'],
        exclude_external_links=True,
        exclude_social_media_links=True,
        exclude_social_media_domains=["facebook.com", "twitter.com"],
        exclude_external_images=True,
    )

    extensions_to_ignore = ignore_file_extensions or ['jpg', 'png', 'svg', 'pdf']

    visited_urls = set(start_urls)
    all_results = {}
    urls_to_crawl = {0: start_urls}
    current_depth = 0
    timeout_errors = []
    aborted_errors = []

    async with AsyncWebCrawler(config=browser_config) as crawler:
        while current_depth <= max_depth:
            urls_at_this_depth = urls_to_crawl.get(current_depth, [])
            filtered_urls = []
            for url in urls_at_this_depth:
                if has_ignored_extension(url, extensions_to_ignore):
                    continue
                if (exclusion_patterns and matches_exclusion_patterns(url, exclusion_patterns)):
                    continue
                filtered_urls.append(url)

            if not filtered_urls:
                break

            print(f"Crawling depth {current_depth} with {len(filtered_urls)} URLs.")

            try:
                results = await crawler.arun_many(urls=filtered_urls, config=run_config, timeout_ms=180000)
            except RuntimeError as e:
                error_message = str(e)
                match = re.search(r'navigating to "([^"]+)"', error_message)
                timed_out_url = match.group(1) if match else "Unknown URL"

                if "Page.goto: Timeout" in error_message:
                    timeout_errors.append(timed_out_url)
                    print(f"URL timed out and was skipped: {timed_out_url}")
                elif "net::ERR_ABORTED" in error_message:
                    aborted_errors.append(timed_out_url)
                    print(f"URL navigation aborted and was skipped: {timed_out_url}")
                continue

            next_urls = []

            for result in results:
                if result.success and result.url not in all_results:
                    all_results[result.url] = process_result(result)
                    if current_depth < max_depth:
                        if result.links and result.links.get('internal'):
                            for link_data in result.links['internal']:
                                full_url = urljoin(result.url, link_data.get('href', ''))
                                if (full_url not in visited_urls and
                                        is_internal_link(result.url, full_url) and
                                        not has_ignored_extension(full_url, extensions_to_ignore) and
                                        not matches_exclusion_patterns(full_url, exclusion_patterns)):
                                    next_urls.append(full_url)
                                    visited_urls.add(full_url)

            urls_to_crawl[current_depth + 1] = list(set(next_urls))
            current_depth += 1

    return {
        "crawled_data": list(all_results.values()),
        "timeout_errors": timeout_errors,
        "aborted_errors": aborted_errors
    }


@app.post("/recursive-crawl")
async def crawl_urls(request: CrawlRequest):
    """
    API endpoint to perform a recursive web crawl starting from a list of URLs.
    """
    if not request.urls:
        raise HTTPException(
            status_code=400,
            detail="A list of URLs must be provided"
        )

    crawl_result = await recursive_crawl(
        start_urls=[str(url) for url in request.urls],
        max_depth=request.max_depth,
        ignore_file_extensions=request.ignore_file_extensions,
        exclusion_patterns=request.exclusion_patterns,
        user_agent=request.user_agent
    )

    crawled_data = crawl_result["crawled_data"]
    timeout_errors = crawl_result["timeout_errors"]
    aborted_errors = crawl_result["aborted_errors"]

    if not crawled_data:
        if timeout_errors or aborted_errors:
            error_details = []
            if timeout_errors:
                error_details.append(f"Timed out URLs: {timeout_errors}")
            if aborted_errors:
                error_details.append(f"Aborted URLs: {aborted_errors}")

            raise HTTPException(
                status_code=504,
                detail=f"All provided URLs failed. Reasons: {', '.join(error_details)}"
            )
        else:
            raise HTTPException(
                status_code=404,
                detail="Failed to crawl any of the provided URLs"
            )

    response_data = {
        "crawled_data": crawled_data
    }

    if timeout_errors or aborted_errors:
        response_message = "Some URLs failed during the crawl. "
        if timeout_errors:
            response_data["timeout_errors"] = timeout_errors
            response_message += f"Timed out URLs: {timeout_errors}. "
        if aborted_errors:
            response_data["aborted_errors"] = aborted_errors
            response_message += f"Aborted URLs: {aborted_errors}. "
        response_data["message"] = response_message.strip()

    return response_data