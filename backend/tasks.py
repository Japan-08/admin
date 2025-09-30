"""
Background tasks for crawl job processing.
"""
import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime
import hashlib
import json

from .db import SessionLocal
from .models import CrawlTarget, CrawlJob, CrawlPage, CrawlJobStatus
from .crawler.spider import CrawlSpider
from .preview import run_preview
from .filters import apply_filters, calculate_content_hash
from .ingestion_stub import publish_document_chunks

logger = logging.getLogger(__name__)


def run_crawl_job(target_id: int, job_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run a crawl job for a specific target.
    
    Args:
        target_id: ID of the crawl target
        job_config: Configuration for the crawl job
        
    Returns:
        Job result dictionary
    """
    db = SessionLocal()
    try:
        # Get the target
        target = db.query(CrawlTarget).filter(CrawlTarget.id == target_id).first()
        if not target:
            raise ValueError(f"Target {target_id} not found")
        
        # Create job record
        job = CrawlJob(
            target_id=target_id,
            status=CrawlJobStatus.RUNNING,
            started_at=datetime.now(),
            job_config=job_config
        )
        db.add(job)
        db.commit()
        
        logger.info(f"Starting crawl job {job.id} for target {target.name}")
        
        # Run the crawl
        result = asyncio.run(_run_crawl_async(target, job, db))
        
        # Update job status
        job.status = CrawlJobStatus.COMPLETED
        job.finished_at = datetime.now()
        job.pages_fetched = result.get('pages_fetched', 0)
        job.pages_processed = result.get('pages_processed', 0)
        job.pages_failed = result.get('pages_failed', 0)
        job.errors_count = result.get('errors_count', 0)
        
        if job.started_at and job.finished_at:
            duration = (job.finished_at - job.started_at).total_seconds()
            job.total_duration_seconds = int(duration)
            if duration > 0:
                job.pages_per_minute = int((job.pages_fetched * 60) / duration)
        
        db.commit()
        
        logger.info(f"Completed crawl job {job.id}: {job.pages_fetched} pages fetched")
        return {
            'job_id': job.id,
            'status': 'completed',
            'pages_fetched': job.pages_fetched,
            'pages_processed': job.pages_processed,
            'pages_failed': job.pages_failed,
            'duration_seconds': job.total_duration_seconds
        }
        
    except Exception as e:
        logger.error(f"Crawl job {target_id} failed: {e}")
        
        # Update job status to failed
        if 'job' in locals():
            job.status = CrawlJobStatus.FAILED
            job.finished_at = datetime.now()
            job.last_error = str(e)
            db.commit()
        
        return {
            'job_id': target_id,
            'status': 'failed',
            'error': str(e)
        }
    finally:
        db.close()


async def _run_crawl_async(target: CrawlTarget, job: CrawlJob, db) -> Dict[str, Any]:
    """
    Async crawl execution.
    
    Args:
        target: Crawl target configuration
        job: Job record
        db: Database session
        
    Returns:
        Crawl results dictionary
    """
    try:
        # Initialize spider
        spider = CrawlSpider(target, job)
        
        # Run crawl
        results = await spider.crawl()
        
        # Process results
        pages_fetched = 0
        pages_processed = 0
        pages_failed = 0
        errors_count = 0
        
        for result in results:
            pages_fetched += 1
            
            try:
                # Apply filters
                if not apply_filters(result, target):
                    continue
                
                # Calculate content hash for deduplication
                content_hash = calculate_content_hash(result.get('content', ''))
                
                # Check for duplicates if dedup is enabled
                if target.dedup_enabled:
                    existing = db.query(CrawlPage).filter(
                        CrawlPage.content_hash == content_hash
                    ).first()
                    if existing:
                        continue
                
                # Create page record
                page = CrawlPage(
                    job_id=job.id,
                    url=result.get('url', ''),
                    title=result.get('title', ''),
                    content=result.get('content', ''),
                    content_hash=content_hash,
                    status_code=result.get('status_code'),
                    content_type=result.get('content_type'),
                    content_length=len(result.get('content', '')),
                    language=result.get('language'),
                    internal_links=result.get('internal_links', []),
                    external_links=result.get('external_links', []),
                    is_new=True
                )
                db.add(page)
                pages_processed += 1
                
                # Publish to ingestion pipeline
                if result.get('content'):
                    await publish_document_chunks([{
                        'url': result.get('url'),
                        'title': result.get('title', ''),
                        'content': result.get('content'),
                        'metadata': {
                            'job_id': job.id,
                            'target_id': target.id,
                            'language': result.get('language'),
                            'content_type': result.get('content_type')
                        }
                    }])
                
            except Exception as e:
                logger.error(f"Error processing page {result.get('url', 'unknown')}: {e}")
                pages_failed += 1
                errors_count += 1
        
        db.commit()
        
        return {
            'pages_fetched': pages_fetched,
            'pages_processed': pages_processed,
            'pages_failed': pages_failed,
            'errors_count': errors_count
        }
        
    except Exception as e:
        logger.error(f"Async crawl failed: {e}")
        raise


def run_preview_job(url: str, preview_config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run a preview job for a URL.
    
    Args:
        url: URL to preview
        preview_config: Configuration for the preview
        
    Returns:
        Preview result dictionary
    """
    try:
        logger.info(f"Starting preview for URL: {url}")
        
        # Run preview
        result = asyncio.run(run_preview(url, preview_config))
        
        logger.info(f"Completed preview for URL: {url}")
        return result
        
    except Exception as e:
        logger.error(f"Preview job failed for URL {url}: {e}")
        return {
            'url': url,
            'error': str(e),
            'success': False
        }
