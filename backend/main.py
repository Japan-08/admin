"""
FastAPI application for the RAGSuite Crawl subsystem.
"""
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
import logging

from .db import get_db, create_tables, check_db_connection
from .models import CrawlTarget, CrawlJob, CrawlPage
from .schemas import (
    CrawlTargetCreate, CrawlTargetUpdate, CrawlTargetResponse,
    CrawlJobResponse, CrawlJobStatusResponse, CrawlPreviewRequest,
    CrawlPreviewResponse, CrawlTargetListResponse, CrawlJobListResponse,
    ErrorResponse
)
from .job_queue import enqueue_crawl_job, enqueue_preview_job, get_job_status
from .preview import run_preview
from .settings import settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="RAGSuite Crawl subsystem API"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create database tables on startup
@app.on_event("startup")
async def startup_event():
    """Initialize the application on startup."""
    try:
        # Check database connection
        if not check_db_connection():
            logger.error("Database connection failed")
            raise Exception("Database connection failed")
        
        # Create tables
        create_tables()
        logger.info("Database tables created successfully")
        
        logger.info(f"{settings.app_name} v{settings.app_version} started successfully")
        
    except Exception as e:
        logger.error(f"Startup failed: {e}")
        raise


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version
    }


# Crawl Target Management Endpoints

@app.post("/api/v1/crawl/sites", response_model=CrawlTargetResponse, status_code=status.HTTP_201_CREATED)
async def create_crawl_target(
    target_data: CrawlTargetCreate,
    db: Session = Depends(get_db)
):
    """Create a new crawl target."""
    try:
        # Validate URL
        if not target_data.base_url:
            raise HTTPException(
                status_code=400,
                detail="Base URL is required"
            )
        
        # Check if target with same name exists
        existing = db.query(CrawlTarget).filter(
            CrawlTarget.name == target_data.name
        ).first()
        if existing:
            raise HTTPException(
                status_code=400,
                detail="Target with this name already exists"
            )
        
        # Create target
        target = CrawlTarget(
            name=target_data.name,
            base_url=str(target_data.base_url),
            depth=target_data.depth,
            cadence=target_data.cadence,
            respect_robots=target_data.respect_robots,
            use_sitemap=target_data.use_sitemap,
            headless_mode=target_data.headless_mode,
            allowlist_patterns=target_data.allowlist_patterns,
            denylist_patterns=target_data.denylist_patterns,
            content_types=target_data.content_types,
            language_detection=target_data.language_detection,
            dedup_enabled=target_data.dedup_enabled,
            user_agent=target_data.user_agent,
            timeout_seconds=target_data.timeout_seconds,
            max_pages=target_data.max_pages
        )
        
        db.add(target)
        db.commit()
        db.refresh(target)
        
        logger.info(f"Created crawl target: {target.name} (ID: {target.id})")
        return target
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create crawl target: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to create crawl target"
        )


@app.get("/api/v1/crawl/sites", response_model=CrawlTargetListResponse)
async def list_crawl_targets(
    page: int = 1,
    per_page: int = 20,
    db: Session = Depends(get_db)
):
    """List all crawl targets with pagination."""
    try:
        offset = (page - 1) * per_page
        
        # Get targets
        targets = db.query(CrawlTarget).offset(offset).limit(per_page).all()
        total = db.query(CrawlTarget).count()
        
        return CrawlTargetListResponse(
            targets=targets,
            total=total,
            page=page,
            per_page=per_page
        )
        
    except Exception as e:
        logger.error(f"Failed to list crawl targets: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to list crawl targets"
        )


@app.get("/api/v1/crawl/sites/{target_id}", response_model=CrawlTargetResponse)
async def get_crawl_target(
    target_id: int,
    db: Session = Depends(get_db)
):
    """Get a specific crawl target."""
    try:
        target = db.query(CrawlTarget).filter(CrawlTarget.id == target_id).first()
        if not target:
            raise HTTPException(
                status_code=404,
                detail="Crawl target not found"
            )
        
        return target
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get crawl target {target_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get crawl target"
        )


@app.put("/api/v1/crawl/sites/{target_id}", response_model=CrawlTargetResponse)
async def update_crawl_target(
    target_id: int,
    target_data: CrawlTargetUpdate,
    db: Session = Depends(get_db)
):
    """Update a crawl target."""
    try:
        target = db.query(CrawlTarget).filter(CrawlTarget.id == target_id).first()
        if not target:
            raise HTTPException(
                status_code=404,
                detail="Crawl target not found"
            )
        
        # Update fields
        update_data = target_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(target, field, value)
        
        db.commit()
        db.refresh(target)
        
        logger.info(f"Updated crawl target: {target.name} (ID: {target.id})")
        return target
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to update crawl target {target_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update crawl target"
        )


@app.delete("/api/v1/crawl/sites/{target_id}")
async def delete_crawl_target(
    target_id: int,
    db: Session = Depends(get_db)
):
    """Delete a crawl target."""
    try:
        target = db.query(CrawlTarget).filter(CrawlTarget.id == target_id).first()
        if not target:
            raise HTTPException(
                status_code=404,
                detail="Crawl target not found"
            )
        
        # Check if there are any running jobs
        running_jobs = db.query(CrawlJob).filter(
            CrawlJob.target_id == target_id,
            CrawlJob.status.in_(['pending', 'running'])
        ).count()
        
        if running_jobs > 0:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete target with running jobs"
            )
        
        db.delete(target)
        db.commit()
        
        logger.info(f"Deleted crawl target: {target.name} (ID: {target.id})")
        return {"message": "Crawl target deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete crawl target {target_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to delete crawl target"
        )


# Crawl Job Management Endpoints

@app.post("/api/v1/crawl/start/{target_id}")
async def start_crawl_job(
    target_id: int,
    db: Session = Depends(get_db)
):
    """Start a crawl job for a target."""
    try:
        target = db.query(CrawlTarget).filter(CrawlTarget.id == target_id).first()
        if not target:
            raise HTTPException(
                status_code=404,
                detail="Crawl target not found"
            )
        
        if not target.is_active:
            raise HTTPException(
                status_code=400,
                detail="Crawl target is not active"
            )
        
        # Check for running jobs
        running_jobs = db.query(CrawlJob).filter(
            CrawlJob.target_id == target_id,
            CrawlJob.status.in_(['pending', 'running'])
        ).count()
        
        if running_jobs > 0:
            raise HTTPException(
                status_code=400,
                detail="Target already has a running job"
            )
        
        # Create job configuration
        job_config = {
            'target_id': target_id,
            'base_url': target.base_url,
            'depth': target.depth,
            'respect_robots': target.respect_robots,
            'use_sitemap': target.use_sitemap,
            'headless_mode': target.headless_mode,
            'allowlist_patterns': target.allowlist_patterns,
            'denylist_patterns': target.denylist_patterns,
            'content_types': target.content_types,
            'language_detection': target.language_detection,
            'dedup_enabled': target.dedup_enabled,
            'user_agent': target.user_agent,
            'timeout_seconds': target.timeout_seconds,
            'max_pages': target.max_pages
        }
        
        # Enqueue job
        job_id = enqueue_crawl_job(target_id, job_config)
        
        logger.info(f"Started crawl job {job_id} for target {target.name}")
        return {
            "message": "Crawl job started successfully",
            "job_id": job_id,
            "target_id": target_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to start crawl job for target {target_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to start crawl job"
        )


@app.get("/api/v1/crawl/status/{job_id}", response_model=CrawlJobStatusResponse)
async def get_crawl_job_status(
    job_id: str,
    db: Session = Depends(get_db)
):
    """Get the status of a crawl job."""
    try:
        # Get job from database
        job = db.query(CrawlJob).filter(CrawlJob.id == job_id).first()
        if not job:
            raise HTTPException(
                status_code=404,
                detail="Crawl job not found"
            )
        
        # Get target name
        target = db.query(CrawlTarget).filter(CrawlTarget.id == job.target_id).first()
        target_name = target.name if target else "Unknown"
        
        # Get queue status
        queue_status = get_job_status(job_id)
        
        # Build response
        response = CrawlJobStatusResponse(
            job_id=job.id,
            target_id=job.target_id,
            target_name=target_name,
            status=job.status,
            progress={
                'pages_fetched': job.pages_fetched,
                'pages_processed': job.pages_processed,
                'pages_failed': job.pages_failed,
                'errors_count': job.errors_count
            },
            timing={
                'started_at': job.started_at,
                'finished_at': job.finished_at,
                'duration_seconds': job.total_duration_seconds
            },
            errors=[job.last_error] if job.last_error else [],
            performance={
                'pages_per_minute': job.pages_per_minute,
                'queue_status': queue_status.get('status') if queue_status else None
            }
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get crawl job status {job_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get crawl job status"
        )


# Preview Endpoint

@app.put("/api/v1/crawl/preview", response_model=CrawlPreviewResponse)
async def preview_crawl(
    preview_data: CrawlPreviewRequest,
    db: Session = Depends(get_db)
):
    """Preview a URL before crawling."""
    try:
        # Enqueue preview job
        preview_config = {
            'headless_mode': preview_data.headless_mode,
            'timeout_seconds': preview_data.timeout_seconds,
            'user_agent': settings.default_user_agent
        }
        
        job_id = enqueue_preview_job(str(preview_data.url), preview_config)
        
        # Wait for preview to complete (in a real implementation, this would be async)
        import time
        time.sleep(2)  # Simulate processing time
        
        # Get preview result
        result = await run_preview(str(preview_data.url), preview_config)
        
        return CrawlPreviewResponse(**result)
        
    except Exception as e:
        logger.error(f"Failed to preview URL {preview_data.url}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to preview URL"
        )


# Legacy endpoint for backward compatibility
@app.post("/recursive-crawl")
async def legacy_recursive_crawl(request_data: dict):
    """Legacy endpoint for backward compatibility."""
    try:
        # Extract data from legacy request
        urls = request_data.get('urls', [])
        max_depth = request_data.get('max_depth', 1)
        ignore_file_extensions = request_data.get('ignore_file_extensions', [])
        exclusion_patterns = request_data.get('exclusion_patterns', [])
        user_agent = request_data.get('user_agent', settings.default_user_agent)
        
        if not urls:
            raise HTTPException(
                status_code=400,
                detail="A list of URLs must be provided"
            )
        
        # Create a temporary target for this crawl
        target_data = CrawlTargetCreate(
            name=f"Legacy Crawl {len(urls)} URLs",
            base_url=urls[0],
            depth=max_depth,
            denylist_patterns=exclusion_patterns,
            user_agent=user_agent
        )
        
        # This would need to be implemented to handle the legacy format
        # For now, return a placeholder response
        return {
            "message": "Legacy endpoint - please use the new API endpoints",
            "suggested_endpoint": "/api/v1/crawl/sites"
        }
        
    except Exception as e:
        logger.error(f"Legacy crawl failed: {e}")
        raise HTTPException(
            status_code=500,
            detail="Legacy crawl failed"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
