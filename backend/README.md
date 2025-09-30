# RAGSuite Crawl Subsystem

A comprehensive web crawling subsystem for RAGSuite, built with FastAPI, PostgreSQL, Redis, and modern web crawling technologies.

## Features

- **RESTful API**: Complete CRUD operations for crawl targets and jobs
- **Advanced Crawling**: Scrapy + Playwright integration for JavaScript-heavy sites
- **Queue System**: Redis-based job queue for scalable crawling
- **Content Filtering**: Allowlist/denylist patterns, content type filtering
- **Deduplication**: Content hash-based deduplication
- **Preview Mode**: Headless browser previews with 3s timeout
- **Performance**: Target 10+ pages/minute with incremental crawling
- **Security**: Robots.txt respect, local-only processing

## Architecture

```
backend/
├── main.py              # FastAPI application
├── models.py            # SQLAlchemy ORM models
├── schemas.py           # Pydantic request/response schemas
├── db.py               # Database configuration
├── settings.py         # Application settings
├── queue.py            # Redis queue management
├── tasks.py            # Background job processing
├── robots.py           # Robots.txt and sitemap handling
├── preview.py          # Playwright preview functionality
├── filters.py          # Content filtering and deduplication
├── ingestion_stub.py   # Document ingestion pipeline
├── crawler/
│   └── spider.py       # Scrapy-based crawler
├── alembic/            # Database migrations
└── tests/              # Comprehensive test suite
```

## API Endpoints

### Crawl Target Management
- `POST /api/v1/crawl/sites` - Create crawl target
- `GET /api/v1/crawl/sites` - List crawl targets
- `GET /api/v1/crawl/sites/{id}` - Get crawl target
- `PUT /api/v1/crawl/sites/{id}` - Update crawl target
- `DELETE /api/v1/crawl/sites/{id}` - Delete crawl target

### Crawl Job Management
- `POST /api/v1/crawl/start/{id}` - Start crawl job
- `GET /api/v1/crawl/status/{id}` - Get job status

### Preview
- `PUT /api/v1/crawl/preview` - Preview URL with headless browser

### Legacy Support
- `POST /recursive-crawl` - Legacy endpoint for backward compatibility

## Installation

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up database**:
   ```bash
   # Create PostgreSQL database
   createdb ragsuite_crawl
   
   # Run migrations
   alembic upgrade head
   ```

3. **Set up Redis**:
   ```bash
   # Start Redis server
   redis-server
   ```

4. **Configure environment**:
   ```bash
   cp env.example .env
   # Edit .env with your configuration
   ```

## Running the Application

1. **Start the API server**:
   ```bash
   uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
   ```

2. **Start the worker process** (in a separate terminal):
   ```bash
   python -c "from backend.job_queue import start_worker; start_worker()"
   ```

3. **Start the legacy Streamlit app** (optional):
   ```bash
   streamlit run app.py
   ```

## Usage Examples

### Create a Crawl Target
```bash
curl -X POST "http://localhost:8000/api/v1/crawl/sites" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Example Site",
    "base_url": "https://example.com",
    "depth": 2,
    "cadence": "daily",
    "respect_robots": true,
    "use_sitemap": true,
    "headless_mode": "auto",
    "allowlist_patterns": [".*example\\.com.*"],
    "denylist_patterns": [".*admin.*"],
    "content_types": ["text/html"],
    "language_detection": true,
    "dedup_enabled": true
  }'
```

### Start a Crawl Job
```bash
curl -X POST "http://localhost:8000/api/v1/crawl/start/1"
```

### Check Job Status
```bash
curl -X GET "http://localhost:8000/api/v1/crawl/status/1"
```

### Preview a URL
```bash
curl -X PUT "http://localhost:8000/api/v1/crawl/preview" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com",
    "headless_mode": "auto",
    "timeout_seconds": 3
  }'
```

## Testing

Run the comprehensive test suite:

```bash
# Run all tests
pytest backend/tests/

# Run specific test files
pytest backend/tests/test_api.py
pytest backend/tests/test_models.py
pytest backend/tests/test_crawler.py

# Run with coverage
pytest --cov=backend backend/tests/
```

## Configuration

The application can be configured through environment variables:

- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_URL`: Redis connection string
- `LOG_LEVEL`: Logging level (DEBUG, INFO, WARN, ERROR)
- `TARGET_PAGES_PER_MINUTE`: Performance target
- `MAX_PAGES_PER_JOB`: Maximum pages per crawl job

## Performance

- **Target**: 10+ pages/minute for simple sites
- **Headless Auto**: 3s/page budget with fallback to Playwright
- **Incremental Crawling**: Change detection with content hashing
- **Queue Processing**: Redis-based job queue for scalability

## Security

- **Robots.txt Respect**: Automatic robots.txt checking
- **Local Processing**: All processing happens locally
- **Content Filtering**: Configurable allowlist/denylist patterns
- **Rate Limiting**: Built-in request delays and timeouts

## Monitoring

- **Health Check**: `GET /health`
- **Job Status**: Real-time job progress tracking
- **Error Handling**: Comprehensive error logging and reporting
- **Metrics**: Pages per minute, success rates, error counts

## Development

1. **Type Checking**: `mypy backend/`
2. **Code Formatting**: `black backend/`
3. **Linting**: `flake8 backend/`
4. **Testing**: `pytest backend/tests/`

## Troubleshooting

### Common Issues

1. **Database Connection**: Ensure PostgreSQL is running and accessible
2. **Redis Connection**: Ensure Redis server is running
3. **Playwright**: Install browser dependencies: `playwright install chromium`
4. **Permissions**: Ensure proper file permissions for data/logs directories

### Logs

Check application logs for detailed error information:
- API logs: Console output
- Worker logs: Console output
- Database logs: PostgreSQL logs
- Queue logs: Redis logs

## Contributing

1. Follow the existing code structure
2. Add tests for new functionality
3. Update documentation
4. Run type checking and tests before submitting
