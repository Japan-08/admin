"""
API endpoint tests for the RAGSuite Crawl subsystem.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from ..schemas import CrawlTargetCreate, CrawlTargetUpdate


class TestCrawlTargetsAPI:
    """Test crawl target management endpoints."""
    
    def test_create_crawl_target(self, client: TestClient, sample_target_data):
        """Test creating a new crawl target."""
        response = client.post("/api/v1/crawl/sites", json=sample_target_data)
        assert response.status_code == 201
        
        data = response.json()
        assert data["name"] == sample_target_data["name"]
        assert data["base_url"] == sample_target_data["base_url"]
        assert data["depth"] == sample_target_data["depth"]
        assert data["cadence"] == sample_target_data["cadence"]
        assert "id" in data
        assert "created_at" in data
    
    def test_create_crawl_target_duplicate_name(self, client: TestClient, sample_target):
        """Test creating a target with duplicate name fails."""
        duplicate_data = {
            "name": sample_target.name,
            "base_url": "https://different.com",
            "depth": 1,
            "cadence": "daily"
        }
        response = client.post("/api/v1/crawl/sites", json=duplicate_data)
        assert response.status_code == 400
        assert "already exists" in response.json()["detail"]
    
    def test_create_crawl_target_invalid_url(self, client: TestClient):
        """Test creating a target with invalid URL fails."""
        invalid_data = {
            "name": "Invalid Target",
            "base_url": "not-a-url",
            "depth": 1,
            "cadence": "daily"
        }
        response = client.post("/api/v1/crawl/sites", json=invalid_data)
        assert response.status_code == 422  # Validation error
    
    def test_list_crawl_targets(self, client: TestClient, sample_target):
        """Test listing crawl targets."""
        response = client.get("/api/v1/crawl/sites")
        assert response.status_code == 200
        
        data = response.json()
        assert "targets" in data
        assert "total" in data
        assert "page" in data
        assert "per_page" in data
        assert len(data["targets"]) == 1
        assert data["targets"][0]["id"] == sample_target.id
    
    def test_list_crawl_targets_pagination(self, client: TestClient):
        """Test crawl targets pagination."""
        response = client.get("/api/v1/crawl/sites?page=1&per_page=10")
        assert response.status_code == 200
        
        data = response.json()
        assert data["page"] == 1
        assert data["per_page"] == 10
    
    def test_get_crawl_target(self, client: TestClient, sample_target):
        """Test getting a specific crawl target."""
        response = client.get(f"/api/v1/crawl/sites/{sample_target.id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["id"] == sample_target.id
        assert data["name"] == sample_target.name
    
    def test_get_crawl_target_not_found(self, client: TestClient):
        """Test getting a non-existent crawl target."""
        response = client.get("/api/v1/crawl/sites/999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    def test_update_crawl_target(self, client: TestClient, sample_target):
        """Test updating a crawl target."""
        update_data = {
            "name": "Updated Target",
            "depth": 3
        }
        response = client.put(f"/api/v1/crawl/sites/{sample_target.id}", json=update_data)
        assert response.status_code == 200
        
        data = response.json()
        assert data["name"] == "Updated Target"
        assert data["depth"] == 3
        assert data["id"] == sample_target.id
    
    def test_update_crawl_target_not_found(self, client: TestClient):
        """Test updating a non-existent crawl target."""
        update_data = {"name": "Updated Target"}
        response = client.put("/api/v1/crawl/sites/999", json=update_data)
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    def test_delete_crawl_target(self, client: TestClient, sample_target):
        """Test deleting a crawl target."""
        response = client.delete(f"/api/v1/crawl/sites/{sample_target.id}")
        assert response.status_code == 200
        assert "deleted successfully" in response.json()["message"]
    
    def test_delete_crawl_target_not_found(self, client: TestClient):
        """Test deleting a non-existent crawl target."""
        response = client.delete("/api/v1/crawl/sites/999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]


class TestCrawlJobsAPI:
    """Test crawl job management endpoints."""
    
    def test_start_crawl_job(self, client: TestClient, sample_target):
        """Test starting a crawl job."""
        response = client.post(f"/api/v1/crawl/start/{sample_target.id}")
        assert response.status_code == 200
        
        data = response.json()
        assert "job_id" in data
        assert "target_id" in data
        assert data["target_id"] == sample_target.id
    
    def test_start_crawl_job_target_not_found(self, client: TestClient):
        """Test starting a crawl job for non-existent target."""
        response = client.post("/api/v1/crawl/start/999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]
    
    def test_start_crawl_job_inactive_target(self, client: TestClient, db_session):
        """Test starting a crawl job for inactive target."""
        # Create inactive target
        target = CrawlTarget(
            name="Inactive Target",
            base_url="https://example.com",
            depth=1,
            is_active=False
        )
        db_session.add(target)
        db_session.commit()
        
        response = client.post(f"/api/v1/crawl/start/{target.id}")
        assert response.status_code == 400
        assert "not active" in response.json()["detail"]
    
    def test_get_crawl_job_status(self, client: TestClient, sample_job):
        """Test getting crawl job status."""
        response = client.get(f"/api/v1/crawl/status/{sample_job.id}")
        assert response.status_code == 200
        
        data = response.json()
        assert data["job_id"] == sample_job.id
        assert data["target_id"] == sample_job.target_id
        assert "status" in data
        assert "progress" in data
        assert "timing" in data
    
    def test_get_crawl_job_status_not_found(self, client: TestClient):
        """Test getting status for non-existent job."""
        response = client.get("/api/v1/crawl/status/999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"]


class TestPreviewAPI:
    """Test preview endpoint."""
    
    def test_preview_crawl(self, client: TestClient):
        """Test previewing a URL."""
        preview_data = {
            "url": "https://example.com",
            "headless_mode": "auto",
            "timeout_seconds": 3
        }
        response = client.put("/api/v1/crawl/preview", json=preview_data)
        assert response.status_code == 200
        
        data = response.json()
        assert "url" in data
        assert "title" in data
        assert "text_sample" in data
        assert "fetch_time_ms" in data
    
    def test_preview_crawl_invalid_url(self, client: TestClient):
        """Test previewing with invalid URL."""
        preview_data = {
            "url": "not-a-url",
            "headless_mode": "auto",
            "timeout_seconds": 3
        }
        response = client.put("/api/v1/crawl/preview", json=preview_data)
        assert response.status_code == 422  # Validation error


class TestHealthCheck:
    """Test health check endpoint."""
    
    def test_health_check(self, client: TestClient):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert "app" in data
        assert "version" in data


class TestLegacyAPI:
    """Test legacy API endpoints for backward compatibility."""
    
    def test_legacy_recursive_crawl(self, client: TestClient):
        """Test legacy recursive crawl endpoint."""
        legacy_data = {
            "urls": ["https://example.com"],
            "max_depth": 1,
            "ignore_file_extensions": ["pdf"],
            "exclusion_patterns": [".*admin.*"],
            "user_agent": "Test-Crawler/1.0"
        }
        response = client.post("/recursive-crawl", json=legacy_data)
        assert response.status_code == 200
        
        data = response.json()
        assert "message" in data
        assert "suggested_endpoint" in data
