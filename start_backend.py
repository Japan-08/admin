#!/usr/bin/env python3
"""
Startup script for the RAGSuite Crawl subsystem.
"""
import subprocess
import sys
import os
import time
import signal
from pathlib import Path

def check_dependencies():
    """Check if required dependencies are installed."""
    try:
        import fastapi
        import uvicorn
        import sqlalchemy
        import redis
        import playwright
        print("✓ All dependencies are installed")
        return True
    except ImportError as e:
        print(f"✗ Missing dependency: {e}")
        print("Please run: pip install -r requirements.txt")
        return False

def check_database():
    """Check database connection."""
    try:
        from backend.db import check_db_connection
        if check_db_connection():
            print("✓ Database connection successful")
            return True
        else:
            print("✗ Database connection failed")
            return False
    except Exception as e:
        print(f"✗ Database error: {e}")
        return False

def check_redis():
    """Check Redis connection."""
    try:
        import redis
        r = redis.from_url("redis://localhost:6379/0")
        r.ping()
        print("✓ Redis connection successful")
        return True
    except Exception as e:
        print(f"✗ Redis connection failed: {e}")
        return False

def run_migrations():
    """Run database migrations."""
    try:
        print("Running database migrations...")
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd="backend",
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("✓ Database migrations completed")
            return True
        else:
            print(f"✗ Migration failed: {result.stderr}")
            return False
    except Exception as e:
        print(f"✗ Migration error: {e}")
        return False

def start_api_server():
    """Start the FastAPI server."""
    print("Starting API server...")
    try:
        subprocess.run([
            "uvicorn", "backend.main:app",
            "--reload",
            "--host", "0.0.0.0",
            "--port", "8000"
        ])
    except KeyboardInterrupt:
        print("\nAPI server stopped")

def start_worker():
    """Start the Redis worker."""
    print("Starting Redis worker...")
    try:
        subprocess.run([
            "python", "-c",
            "from backend.queue import start_worker; start_worker()"
        ])
    except KeyboardInterrupt:
        print("\nWorker stopped")

def main():
    """Main startup function."""
    print("🚀 Starting RAGSuite Crawl Subsystem")
    print("=" * 50)
    
    # Check if we're in the right directory
    if not Path("backend").exists():
        print("✗ Please run this script from the project root directory")
        sys.exit(1)
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Check database
    if not check_database():
        print("Please ensure PostgreSQL is running and configured")
        sys.exit(1)
    
    # Check Redis
    if not check_redis():
        print("Please ensure Redis is running")
        sys.exit(1)
    
    # Run migrations
    if not run_migrations():
        sys.exit(1)
    
    print("\n🎉 All checks passed! Starting services...")
    print("=" * 50)
    
    # Start services
    try:
        # Start API server in the main process
        start_api_server()
    except KeyboardInterrupt:
        print("\n👋 Shutting down...")

if __name__ == "__main__":
    main()
