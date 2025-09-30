"""
Redis queue system for crawl job management.
"""
import redis
from rq import Queue, Worker
from rq.connections import RedisConnection
from rq.job import Job
from typing import Optional, Dict, Any
import logging
from datetime import datetime, timedelta

from .settings import get_redis_url

logger = logging.getLogger(__name__)

# Redis connection
redis_conn = redis.from_url(get_redis_url())

# Queue instances
crawl_queue = Queue('crawl_jobs', connection=redis_conn)
preview_queue = Queue('preview_jobs', connection=redis_conn)


def enqueue_crawl_job(target_id: int, job_config: Dict[str, Any]) -> str:
    """
    Enqueue a crawl job for processing.
    
    Args:
        target_id: ID of the crawl target
        job_config: Configuration for the crawl job
        
    Returns:
        Job ID string
    """
    try:
        job = crawl_queue.enqueue(
            'backend.tasks.run_crawl_job',
            target_id,
            job_config,
            timeout='1h',  # 1 hour timeout
            job_id=f"crawl_{target_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )
        logger.info(f"Crawl job enqueued: {job.id} for target {target_id}")
        return job.id
    except Exception as e:
        logger.error(f"Failed to enqueue crawl job: {e}")
        raise


def enqueue_preview_job(url: str, preview_config: Dict[str, Any]) -> str:
    """
    Enqueue a preview job for processing.
    
    Args:
        url: URL to preview
        preview_config: Configuration for the preview
        
    Returns:
        Job ID string
    """
    try:
        job = preview_queue.enqueue(
            'backend.tasks.run_preview_job',
            url,
            preview_config,
            timeout='30s',  # 30 second timeout for previews
            job_id=f"preview_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        )
        logger.info(f"Preview job enqueued: {job.id} for URL {url}")
        return job.id
    except Exception as e:
        logger.error(f"Failed to enqueue preview job: {e}")
        raise


def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
    """
    Get the status of a job.
    
    Args:
        job_id: Job ID to check
        
    Returns:
        Job status dictionary or None if not found
    """
    try:
        job = Job.fetch(job_id, connection=redis_conn)
        return {
            'id': job.id,
            'status': job.get_status(),
            'created_at': job.created_at,
            'started_at': job.started_at,
            'ended_at': job.ended_at,
            'result': job.result if job.is_finished else None,
            'exc_info': job.exc_info if job.is_failed else None,
            'meta': job.meta
        }
    except Exception as e:
        logger.error(f"Failed to get job status for {job_id}: {e}")
        return None


def cancel_job(job_id: str) -> bool:
    """
    Cancel a job.
    
    Args:
        job_id: Job ID to cancel
        
    Returns:
        True if cancelled successfully, False otherwise
    """
    try:
        job = Job.fetch(job_id, connection=redis_conn)
        job.cancel()
        logger.info(f"Job cancelled: {job_id}")
        return True
    except Exception as e:
        logger.error(f"Failed to cancel job {job_id}: {e}")
        return False


def get_queue_stats() -> Dict[str, Any]:
    """
    Get queue statistics.
    
    Returns:
        Dictionary with queue statistics
    """
    try:
        return {
            'crawl_queue': {
                'length': len(crawl_queue),
                'failed': len(crawl_queue.failed_job_registry),
                'scheduled': len(crawl_queue.scheduled_job_registry),
                'started': len(crawl_queue.started_job_registry),
                'finished': len(crawl_queue.finished_job_registry)
            },
            'preview_queue': {
                'length': len(preview_queue),
                'failed': len(preview_queue.failed_job_registry),
                'scheduled': len(preview_queue.scheduled_job_registry),
                'started': len(preview_queue.started_job_registry),
                'finished': len(preview_queue.finished_job_registry)
            }
        }
    except Exception as e:
        logger.error(f"Failed to get queue stats: {e}")
        return {}


def cleanup_old_jobs(days: int = 7) -> int:
    """
    Clean up old completed jobs.
    
    Args:
        days: Number of days to keep jobs
        
    Returns:
        Number of jobs cleaned up
    """
    try:
        cutoff_date = datetime.now() - timedelta(days=days)
        cleaned = 0
        
        # Clean up crawl queue
        for job_id in crawl_queue.finished_job_registry.get_job_ids():
            job = Job.fetch(job_id, connection=redis_conn)
            if job.ended_at and job.ended_at < cutoff_date:
                job.delete()
                cleaned += 1
        
        # Clean up preview queue
        for job_id in preview_queue.finished_job_registry.get_job_ids():
            job = Job.fetch(job_id, connection=redis_conn)
            if job.ended_at and job.ended_at < cutoff_date:
                job.delete()
                cleaned += 1
        
        logger.info(f"Cleaned up {cleaned} old jobs")
        return cleaned
    except Exception as e:
        logger.error(f"Failed to cleanup old jobs: {e}")
        return 0


def start_worker():
    """
    Start a worker process to process jobs.
    This should be run in a separate process.
    """
    try:
        with RedisConnection(redis_conn):
            worker = Worker([crawl_queue, preview_queue])
            logger.info("Starting worker...")
            worker.work()
    except Exception as e:
        logger.error(f"Failed to start worker: {e}")
        raise
